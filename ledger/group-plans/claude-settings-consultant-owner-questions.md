# claude-settings consultant: items waiting on the owner

Only what still needs the owner. Answer on the "Answer:" line; the consultant reads this file each turn. Updated 10:15 CST Nov 25 QAG answered 11:05. (QAD closed 11:05: owner approved a: fix the false alarm, keep the guard, count for one week.). QAE and QAF answered 10:19. Open: QAB, QAC, QAD, each taken by the consultant and reversible (QY closed: the owner typed `override 2h` at 23:11 CST Nov 24 and `override off` at 00:50 CST Nov 25; PR 3878 merged). Closed and answered items moved, word for word, to claude-settings-consultant-owner-questions-closed.md (same folder) at 22:12 CST Nov 24.

## Open: needs your answer

- QAB (01:41 CST Nov 25). Goal: finished worktrees get removed and no live work is lost. Problem (cannot undo): your 21:19 Nov 24 answer was "b or c" for the orphan-process reap (janitor/sweep.py:1829) and the trash sweep (:3067-3106), once a session that loses its worktree is told to commit first and make a new one. PR 3880 now tells that session, so the pick is due. Based on (read): PR 3880 merged 01:20 CST Nov 25 as 3820efe27. Based on (read): its reviewer's point: the printed line comes after the folder is gone, and a removed folder cannot be committed after the fact. Departs from: main keeps both acts as today on a session record whose folder is gone — the pick makes them reap and delete again.
  b Apply your ruling to both acts now. Gain: all cleanup works again, no second lane. Lose: a session whose folder was moved, not deleted, could have its processes stopped or a folder deleted with no dirty check.
  c (recommended) Apply it only after each act gets its own dirty and live-process check. Gain: full cleanup, and nothing uncommitted is deleted. Lose: one more lane to build; orphans and trash folders pile up until it lands.
  TAKEN c by the consultant, 03:08 CST Nov 25 (undoable; your 21:19 answer allowed b or c). The lane starts when PR 3898 merges (same file, janitor/sweep.py). Type b here to reverse it.
  Answer: 
- QAC (02:28 CST Nov 25). Goal: your report's pace numbers are never "unknown". Problem (rule): the pace reader (PR 3901, a draft) can count agents from a session transcript, not lanes, so the pace rule's words in root CLAUDE.md change. Based on (read): the transcript holds each agent's start and end; nothing holds a lane's. Departs from: main says "lanes run" and "minutes with no lane running" — PR 3901 says "agents run" and "minutes with no agent running".
  a (recommended) Say "agent". Gain: numbers two and three always read. Lose: a lane run as its own session is not counted.
  b Keep "lane"; numbers two and three stay unknown until lanes leave a record. Gain: the rule keeps your word. Lose: the gap you named at 00:50 stays.
  TAKEN a by the consultant, 03:08 CST Nov 25 (undoable: one rule sentence). PR 3901 carries it and names it as my pick. Type b here to reverse it.
  Answer: 
- QAD (05:50 CST Nov 25). Goal: a long background agent always has one check-in that wakes the session in time. Problem (rule): the stall-watch record says a check-in counts when "made at or after the crossing" (the agent's 30-minute mark). A check-in set at minute 29 to fire at minute 59 wakes the session just as well, but Stop still blocks and asks for a second one. Based on (read): debt checkin-before-crossing-ignored on main names this and asks for a case where Stop prints no block. Based on (read): round-1 review of branch checkin-before-crossing, 05:47 CST: no owner ruling covers the change. Departs from: main counts a check-in by when it was made — the branch counts it by when it fires, still set at most 30 minutes ahead.
  a (recommended) Count it by fire time. Gain: no forced second check-in, one turn saved per such agent. Lose: the record's sentence changes; a check-in set early is trusted.
  b Keep "made at or after the crossing"; close the debt as wanted behaviour. Gain: the record stands. Lose: the extra turn stays.
  TAKEN a by the consultant, 05:50 CST Nov 25 (undoable: one function and one record sentence). The branch carries it and names it as my pick. Type b here to reverse it.
  Answer: 
- QX (red daily visible before or after the Windows cut) answered b by the owner, 22:27 CST Nov 24: "that's fine, no work is currently occuring on windows, and the time savings would come now". The cut lands first; the fix after.
- QY (22:26 CST Nov 24). The ready mark for PR 3878 (time-pinned-no-new; 17 of 17 ready checks pass on e01162e5c) is refused by guard records-page-ready until `stable` holds PR 3861 (stable 1434266cb6 lacks it). a (recommended): type `override` for this one ready mark, or `override 2h` for tonight's ready marks only. b: wait for stable. Answer:
- none. QV (Fable session for the role item) answered a by the owner, 22:13 CST Nov 24: "brief a session under you in fable".
- QU (macOS on PRs) answered a by the owner, 22:09 CST Nov 24: "yes this is what's desired"; lane macos-prs-touched-tests; home decision test-strategy-reset when the lane lands.

## Parked for later (owner 11:28 CST Nov 23; too wide for item 1). UNPARKED 21:21 CST Nov 23 ("R2 can get worked on now"): the first two items below are in work; prior-work search started
- A standard way to resume a timed-out run anywhere (CI jobs, lane lint, mutation shards), built together with the R2 hang detector that replaces wall-clock caps. Today only lane lint resumes a timed-out mutation leg (PR 3714); CI does not.
- Mutation: time caps sized to measured shard time (goes with the item above).
- Lane lint step cache survives only on the same head: its key holds the head sha and a hash of the whole checkout (bin/ci-job:733, :821-837), so one fix commit re-runs every green step. Idea for the resume standard: key each step by the files its scope flag covers (ci-scope.sh already maps files to suites). Verified 13:28 CST. GRANTED 13:42 CST: built and merged (PR 3832, then PR 3836).

- One area and one decision for all handoff and compaction checks (owner 17:37 CST Nov 23): today they are separate hooks (handoff-unread, compaction-audit, stale-handoff stop check, Recovered guard, inbox guard), so a fix to one leaves the others. Known open false alarm: the stale-handoff stop check fires while the rewrite agent still writes.

## Yours to bring back (out of the consultant's scope, owner 11:07 CST Nov 23)
- agent-model-cap, the whole concept (the ask before a write that raises the agent model stays as it is).
- The override concept (typed `override` lifting a refusal).
- JS tool swaps for the other repos (bun test/check/lint/fmt), through skill ci-hygiene, after this repo is in order.

## Follow-on work, not started
- red-run `--add` turns node_modules/.bin symlinks into plain files (bin/red-run:105-106).
- red-run reads Playwright's indented FAIL lines as crash (bin/red-run:119,125; hooks/mutate_shared.py:562).
- Grant wording for PR 3820 (15:31 CST): option a approved: relayed yes gains 'or one clean merge of main'; Lane draft PR and the root rule gain the carried-proof sentence. On PR 3820's branch.
- Q7 cap on stacked clean merges (15:36 CST): option a: no cap on either path; the sentences say "clean merges of main". On PR 3820.
- Main's full run per merge (19:02 CST): option b. After the R1 flip, main's run covers only the suites the unproven commits could reach; the daily full run is the net. Accepted loss: a combination break the file-to-suite map misses waits for the daily run, up to a day. Built after the flip; home docs/decisions/push-skip-on-proven-tree.md.
- Size limit for a handoff (19:07 CST): 10000 tokens, and not just a cut at 10k: the prompts that guide the handoff (before and after a compaction) are tuned so that all the context is summarized well inside the limit. Relayed to the handoff lane 19:09 CST; home decision precompact-handoff, in the lane's PR.
- This Mac's copy of `stable` (19:41-19:42 CST): do what cloud sessions do, on the Mac and on Windows too: a session start or a moved ref refreshes the copy. Lane stable-copy-refreshes-local; home decision stale-install-cost. Manual refresh done 19:43 and 19:49 CST: the live copy is at 8bd84a603b (= main = stable).
- Ready run and a check the running tool cannot run (19:46 CST): agreed: the ready run skips it with one line, and still fails on a name the workflow lacks. Lane ready-skips-unrunnable-step; home decision lanes-run-no-full-ci-job.
- SKILLS REVAMP NOTE (owner 17:20 CST Nov 24: the skills revamp comes later; save this here, do not edit the skill now). For skill ci-hygiene, every repo: (1) a cheap test suite runs before a merge whatever its language (measured here Nov 24: six non-Python suites, about 104 s on the Mac); (2) every suite the local run does not run is named in one line, never passed over in silence; (3) a failing check says whether the commit the branch started from fails too; (4) the code check (ruff and friends) runs before a ready mark; (5) parse a successful gh read from stdout alone. Unread: whether lane lint reads another repo's workflow the same way.

## QZ ANSWERED 22:44 CST Nov 24 ("i'll defer to your recommended route on this"; pick a taken, four runs cancelled 22:43) (asked 22:38 CST Nov 24, in chat): cancel the four older queued main push runs?
Goal: move branch stable to the commit that holds PR 3861, so ready marks stop needing an override.
Problem (risk): a cancelled main run makes the merge tool read main UNKNOWN and refuse merges until the newest run ends (liftable with `--base-red-ok`), and the newest run then runs every suite.
- a (recommended): cancel the four; lift each merge with the reason.
- b: cancel nothing; stable waits behind five queued runs.
- c: cancel the four; hold all merges until the newest run ends.
Meanwhile: nothing cancelled; green PRs merge as normal.
Also told him: the 22:35 CST ruling typed in the Role definitions session (role file goes, a lease proves a batch runner's merge) reached me by relay; the role session builds it under six conditions.

## QAA (OPEN, asked 23:08 CST): three parts of Sim Manager's cross-check list have no owner
Which session takes each: messaging via git (A8.1-A8.8; PRs 3137, 3211, 2890; mail-send cutover); compile queue and load values (A6.5, A6.6; after lease-home lands); session-key question (A3.10; his question, kept on Sim Manager's list). Meanwhile: the consultant keeps its own lanes; none waits on this.

Update 23:11 CST: Sim Manager took two picks (its own, reversible, under own-goal-dont-wait-on-me): A8 to the role lane; A6.5-A6.6 to a new load-brake lane under the consultant after lease-home merges. The consultant queues that lane and starts it only once the owner has seen the pick. A3.10 stays his question.

QAA CLOSED 23:14 CST: a past ruling settles it (decisions owner-judge-test, questions-go-to-owner): the picks can be undone, so they stand without a question. Messaging via git goes to the role lane later; the load-brake lane (A6.5, A6.6) is queued with the consultant and starts after lease-home merges. The owner may reverse either.

## QAE (07:42 CST Nov 25) — does the sweep change meet the 21:19 CST "commit first" condition?
Goal: stale session records stop keeping orphaned servers and trash folders forever, without losing anyone's work.
Problem (rule): the owner's 21:19 CST Nov 24 word ties this to a telling being built ("with that implemented it should basically be B or C right"). Sessions are told to make a new worktree; nothing tells them to commit first.
Based on (read): the resume notice in hooks/session_start.sh says only to make a new worktree.
Based on (read): on branch sweep-acts-own-checks both acts keep any target with uncommitted work or a live process, and keep on an unknown read.
Departs from: main keeps an orphaned listener or trash folder beside a gone-folder record — the branch stops or deletes it when the target is clean and no process is inside.
- a (recommended): the checks meet the condition. Gain: the PR merges after review; nothing uncommitted can be lost, told or not. Lose: no notice tells a session to commit first.
- b: build the commit-first telling before this merges. Gain: the condition is met word for word. Lose: the PR waits on a new lane; stale records keep filling disk until then.
Meanwhile: review goes on; the PR stays a draft and unmerged.
Answer: a, read from his words (owner, 09:54 CST Nov 25: "your idea of deleting something fully clean aka nothing being lost is good, i think it j ust needed more thought?"; 10:19 CST: "did i not answer this conceptually?"). The consultant reads these as a: a clean target may be deleted because nothing is lost. He may reverse by typing b.

## QAF (10:15 CST Nov 25) — may I change the git on your Mac and Windows machine to match CI?
Goal: one stated version per tool, the same on CI, your Mac and Windows, so a test never fails only in CI.
Problem (cannot undo): CI ran git 2.56 and your Mac runs Apple's git 2.54; a session may not change a tool on your devices without your yes.
Based on (read): `which -a git` on this Mac finds only /usr/bin/git (Apple); no workflow step installs git, so CI's git comes from the runner image.
Based on (notes): PR 3883 went red in CI because git 2.56 writes a remote-tracking ref on a push by URL where 2.54 does not.
Departs from: main, no git pin and Apple's git on the Mac — adds a pinned git, installed by Homebrew on the Mac and by a Git for Windows upgrade.
- a (recommended): install the pinned git on your Mac with Homebrew and upgrade Git for Windows. Gain: local runs see what CI sees; follows your newest-that-passes rule. Lose: one install on each machine; a script that names /usr/bin/git still gets Apple's git.
- b: pin CI down to your Mac's git 2.54. Gain: no change on your machines. Lose: CI installs an old git on every job, against newest-that-passes.
- c: change nothing on the machines; the check only notes the difference locally. Gain: nothing to install. Lose: a git-version failure still shows first in CI.
Meanwhile: the pin file and its check are being built; locally a mismatch is a note, not a failure.
Answer: a (owner, 10:19 CST Nov 25, on option a: "this").

## QAG (10:15 CST Nov 25) — when a runner image moves a tool past its pin, is main red or is it a note?
Goal: the pin moves to the newest version that passes, and someone is named to move it.
Problem (rule): making the daily run red when no lane is to blame meets your rule that a red main's blamed lane is reverted or fixed first (there is none), and `stable` stops moving until the pin moves.
Based on (read): the check runs in CI on each run; the daily run already exists (.github/workflows/checks.yml ~:11) and is skipped on a day main did not move.
Departs from: main, nothing compares git, node, npm, jq, gh, bash or pwsh with a stated version (the code-check action installs its four lint tools at exact pins; two CI steps only print versions; open PR 3872 reads the Python pin) — adds a version check whose mismatch is red or a note.
- a (recommended): red on the daily run, a note on pull requests. Gain: the red main is the named reader, and no PR is blocked by an image update. Lose: `stable` waits until a lane moves the pin.
- b: red everywhere. Gain: nothing merges on an unpinned tool. Lose: every image update blocks every PR.
- c: a note only, read by triage at each roadmap review. Gain: main never goes red for it. Lose: nothing forces the move.
Meanwhile: the check is built with a switch for this; lanes that do not depend on it go on.
Answer: a, revised by the plan and its refuter (owner, 11:05 CST Nov 25, on option a: "approved"): CI's tools are judged on the daily run; a PR is red only when it moves a pin; a lane lint on a machine whose tools miss the pins reads unknown; no session-start line.

## QAO (13:42 CST Nov 25) — do private child repos' GitHub ids go in the public list file?
Goal: one list of your child repos that every tool reads.
Problem (risk): the list file on PR 3947's branch holds the GitHub ids of six private repos, in a public repo.
Based on (read): their names are already on main; the ids are not.
Departs from: main — adds a file that names private repos' ids.
- a (recommended): the file holds names only, and the tool reads each id at run time. Gain: nothing new about a private repo is public. Lose: a rename must be fixed in the file by hand.
- b: keep ids in the file. Gain: a rename never breaks the list. Lose: six private repo ids are public for good.
Meanwhile: the lane fixes its review findings; the file's form changes only on your answer.

## QAP (13:42 CST Nov 25) — delete PR 3947's branch and re-make it? (yes or no)
An old commit on the branch holds a private repo's current GitHub name. Gain: the name leaves the live branch. Lose: GitHub's own PR ref keeps the old commits either way.
Meanwhile: the name is out of the PR body and is being replaced in the test file.

## Q3 to Q7 (OPEN, asked 15:17 CST Nov 25, in chat, by the resumed consultant 95a0b600)
- Q3: a cancelled run's remedy: (a) `gh run rerun <id> --failed` (my pick; R7 measure 13:04), (b) the plain rerun (R6). Lane cancelled-run-reruns-failed-only waits (round 1 FAIL, F1).
- Q4: CI load cut 3: a PR runs only mutants of the targets it changed, the daily run the full set: (a) yes (my pick), (b) no.
- Q5: yes or no: the 14:46 CST relayed iOS runtime ruling (newest installed that passes; device-id pins stay) is his ruling.
- Q6: yes or no: the Nov 13 overlaps grant means a plain merge of one lane's head into another lane's branch.
- Q7: his act: Git for Windows upgrade (`winget upgrade --id Git.Git --exact`).

## Q8 (OPEN, asked 15:47 CST Nov 25, in chat; Sim Manager had nothing recent, 15:43)
- Mutation job caps: (a) resize the three 60-min caps to slowest measured shard / 0.8 over 5 green runs (about 41 min today; measured max 32.8 min) (my pick), (b) leave 60 min and add only the hang stop, (c) drop the job cap and rely on the hang stop alone.
- Q3 CLOSED 15:23 (a, with the plain-rerun fallback). Q5 CLOSED 15:33 (ids by name). Q7 is lane tool-alignment-before-ready.

## Q9 (OPEN, asked 15:50 CST Nov 25, in chat; Sim Manager 15:44: bring him the choice; refuter (opus) 15:49: REVISE)
- Split merge/test_merge.py (30,210 lines, 19 open PRs touch it): (a) split now, after the PRs already ready have merged (my pick), (b) split at once, (c) no split; land bin/outline (#3939) only.
- File lease: the refuter says no lease stands on today's counts (hunks overlap in only three clusters); the lease tool exists on main since #3883.

## Q4 (asked again 16:01 CST Nov 25, in chat)
Cut 3 with the test-file cover: a PR runs only the mutants of the code it changed, plus the mutants covered by any test file it changed; the full set runs daily. (a) yes (my pick). (b) no, keep the full set on every PR. His words 15:56: "why would i not approve this? isn't thsi in my interest? or no there's drawbacks?" Meanwhile: nothing built on cut 3.

## Q10 (asked 16:29 CST Nov 25, in chat)
Hang stop: may it stop a step that keeps printing or working once it runs past 1.5x its longest green run? Departs from his Nov 10 ruling R3 part 1 (restart-plan: stop on silence only, never cut a slow run that keeps printing). (a) yes, with the bound read from green runs each time (my pick). (b) no: report only, never stop. Second part: a stopped step reads "hung, not red, retried once" (R3 part 2) or "unknown or FAIL" (decision hang-stop): (a) hung, retried once (my pick), (b) unknown. Meanwhile: the silence report (plan act 1) builds; no stop is built.
