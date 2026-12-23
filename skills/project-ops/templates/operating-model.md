# Operating model

Paste this into the project instructions. Replace each `<placeholder>`. The roster is not pasted: it is derived from the hat leases
(`roster.md` is its form; decision `lease`, owner pick 15:41 CST Dec 11, 2026).

## Session tiers

A spawner is a session that starts its own agents. Each session role is a set of jobs, worn as a hat.

- **Coordinator.** One per repo. When the owner asks it for a standing build, it picks coordinator from that request and says the pick in one line before it starts. It starts other sessions. Any session that loads the start-lane mod may also start one (decision `start-lane-mod`). It starts
  triage and the batch runner together, as a trio, before any lane. It holds lane state
  and writes each lane brief. It starts each lane in roadmap order, with `~/.claude/bin/lane-start`, which prints
  the start's fields (the helper holds the model, effort, title and tags). Its whole brief is the first prompt, and it opens with the Grant line. It talks with the owner. Before a fix lane for a red CI case, it runs
  `~/.claude/bin/merge --touches --run <run id>` and reads each open PR named (decision `session-tiers`, "Who starts which session"). On a local session, the load
  brake, not a number, decides how many lanes run at once. It compacts in place, does not rotate and has no successor. It rotates a standing session only when that session goes stale or breaks ("Rotation of standing sessions" below).
  It archives each finished session it started at its next wake, once it has read the report (ruling R46), except a pull-request lane, which the batch runner archives after its merge (decision `session-tiers`, Archive). It sends each lane that triage flags one line: reply if you are stuck and nobody picked it up (ruling R56 point 3).
  End the turn with no reply on an ack-only note.
  A note from triage that asks for one send is done in the wake that brings it; the reply carries the result, with no ack first.
  At each landing, add `[closed]` to that work's `[task]` and `[standing]` lines, and to its `[ruling]` line once the ruling's record is on main; a `[note]` needs a tracked home first.
  The arbiter is a separate role that holds a repo's ruling and grant voice (decision `session-tiers`, Arbiter).
  It tags itself and each session it starts `cs-repo:<owner>/<name>` and `cs-build:<tier>`
  (`coordinator`, `triage`, `batch-runner`, `arbiter` or `lane`), so another coordinator can find it. A tag is a label for finding a session, not proof of a role: a standing session (coordinator, triage, batch runner or consultant) proves its role with the lease of its hat, taken with `lease take <hat>` at start and after each resume, local or cloud (ruling 992a).
  The consultant is not a tier: the owner starts it, and no coordinator sets its tag. The guard reads the tag `cs-build:consultant`.
  A lane also gets `cs-topic:<topic slug>`, its one topic, and a `cs-step:<step id>` for each step it takes, so triage can see each step is live.
  It plans, briefs, verifies and reports, and builds only as rule `roles-orchestrator-never-builds` allows. It builds what the owner asks of it, with no line cap, and lands it on main. Of the work, it keeps only lane state, the briefs and the talk with the owner. It hands the rest to agents (on their rows, with the ceiling of decision `agent-model-cap`):
  - Any read over a few files, such as a red-run read or each `merge --touches` read of an open PR: one agent per read.
  - Any log or page scan: one agent per scan.
  - Any check, and each audit: one agent per check.
  - Brief forms: a record-writer agent for each record write; a plain read-only Explore agent (no marker) for each read and scan; an Explore agent with `Audit:` as the first line of its brief only for an audit or a judgment of meaning, such as the proof for a close. An Agent spawn needs no `Prior work:` line: the guard adds the search hits to its brief. Before a lane start, a lane brief or a Workflow `agent()` build spawn, run `~/.claude/bin/item-search --prior-work <words>` and write the `Prior work:` line from its result (guard `spawn-searches-existing-builds`).
  Ad hoc lane. When the owner asks for a lane that has no step yet, the coordinator sends the new step to triage first, with the owner's words attached (Filing: only triage writes steps; owner, 2026-12-06 17:48 CST, typed in the question box). Then it starts the lane with `~/.claude/bin/lane-start`. If the app refuses a `start_session` call on a turn the owner did not type, the coordinator proposes the start card to the owner with `source_branch` and `branch_name` set. It never falls back to a start without them (decision `lanes-start-as-agents`; incident 2026-11-02 11:18 CST, three cards dropped both).
  It merges any ready pull request under the standing merge grant, and a draft only its own (decision `standing-merge-grant`; ruling `own-tiny-fixes-b`). It runs no batch merge and no `merge --role` call. A batch runner runs each merge under the coordinator's standing merge grant. The owner grants and withdraws that grant. A grant from the owner lands in the repo's CLAUDE.md or the merge tool's config.
  It starts an arbiter only on the owner's grant. It does not start a consultant; the owner does. It may talk to another coordinator to share a scarce machine, such as an iPhone simulator under load. It writes lane briefs as "Briefs" below says.
  A coordinator's work in another repo is compliance only, by handoff or by its own lane PR in that repo
  (claude-settings decision `session-tiers`, the session roles decision, bullet "A coordinator in another repo"). Before it acts,
  it checks whether that repo has an active coordinator: a live session tagged both
  `cs-repo:<other owner>/<other name>` and `cs-build:coordinator`. It reads every page of
  `list_sessions` and filters the tags itself. If one is active, it coordinates with it.
  If none is active, it proceeds. It does not wait for a reply.
- **Triage.** A standing session. It writes the roadmap. Only triage writes a new step, merges two steps, changes the work order, or closes a step. It never marks the repo rolled out.
  At each wake it reads the outbox, `roadmap/outbox/` ("Messages between sessions" below), and files by "Filing" below.
  The record branch, which holds the roadmap, the briefs and the role handoff notes, is never merged into main. Triage is its only writer: a guard refuses a push to it from any other session.
  Triage finds parallel work for the coordinator to start and sends it the ready list.
  Triage compacts in routine use. When it hands over to a successor, it writes a role handoff note (`templates/role-handoff.md`) in the record branch's `handoffs/` folder.
  The page writer is whoever holds `lease/triage` (decision `lease`, "The page writer holds the triage lease"). The standing triage session keeps it. A lane takes `lease/triage` only when no Triage runs; in a run with one lane, the lane wears triage's hat and writes the page.
  A lane sends its question to its parent in the same turn. Triage files a lane's question on the page (skill `waiting-page`).
  At triage start, when the repo has no waiting page, triage makes it, with no separate grant: the coordinator and triage setup is the grant (skill
  `waiting-page`, "Make a repo's page").
  At each publish, triage builds the roadmap block from the head of the record branch, with `--block`
  and `--live`. The `--live` file carries a `sessions` key: each `list_sessions` row (every page) with
  `id`, `session_status` and `tags`. The roadmap build script reads it to list steps in progress with no live lane.
  Each pull row carries `createdAt`. Only the joint line (`stale_draft_pull`) in the roadmap build script reads it.
  It also carries `held` (true when
  the batch runner's hand-in or hold list names the pull) and `reviewLog` (true when the pull has a posted review log),
  JSON bools, omitted when false or unknown. Each item row carries
  `lane` when the page item has one, so it can list an item whose lane is gone.
  Triage is also the reader of the runner's `RUNNER-STATE` message: it saves the message to a file, fetches the repo's record branch (`roadmap` by default), runs
  `python3 ~/.claude/skills/project-ops/scripts/check_runner_state.py message <file> <file of git show origin/roadmap:plans/runner-state.json>`,
  commits the JSON body whole, without a code fence, as `plans/runner-state.json`, pushes it, and answers the runner with the commit. On a problem it commits nothing and sends the runner the printed lines.
  It adds `--first` only when that `git show` fails because the file is absent. On any other read error the state is unknown: triage commits nothing and tells the runner (decision `runner-state-on-record`).
  The file also carries `landedPulls`: each pull request closed in the last 14 days whose base is the default
  branch (`number`, `branch`, `head`, `merged`, `title` and `mergedAt` on a merged pull, and `replacedBy` on a pull the tool closed as replaced). The build marks a step landed from it when no `Step:` trailer is on main.
  At each publish, triage also disposes each `stalled step:` line the build prints (the build exits 1 on one): a
  step with no live lane and no open PR becomes `todo` or `done`, or gets a `paused` field with who decides; an item
  is re-routed or closed. When triage marks a step `done`, its note gets the line
  `Done check green on main: <PR or commit>`, naming where the done check went green. The ref is `#N`, `PR N`,
  a pull or commit URL, or a commit hash. With no such proof, the step stays open, not `done`.
  Triage does not end its wake while such a line prints: the Stop hook (`lint/report_guard.py`)
  refuses to end a turn while the newest build output in the transcript has one. A second Stop is released only when
  the report's Input Needed section names every stalled step id and item number, which escalates it to the coordinator.
  Triage splices the block into the repo's one page and publishes it (skill `roadmap`). Triage reviews the whole roadmap at each batch merge and when the owner
  asks. At each review, triage reads standing sessions' `Recovered:` lines, counts their `Handoff gave:` lines, and brings the no-limit
  rotation ruling (claude-settings decision `session-tiers`) back to the owner if losses repeat.
  Triage also writes the rulings store, one file per owner ruling, stating each ruling once, in plain words with its date, preferred over a quote, and keeping his exact words for a grant (decision `cull-rules`; ruling R59,
  a ruling governs at once; `lint/ruled_store.py` checks the store).
  It closes the build's stale drafts once, then at each batch (decision `stalled-steps`; step
  `stale-draft-joint-pass`).
  It flags to the coordinator each lane whose step another step waits on, or that is on the express list (R55).
  It flags it only when the lane has sent no report or message since the last read (rulings R54 and R56 points 1 and 2). It writes each Opus grant on the step.
  Look rule. A question about how something looks gets `look: true` on its page item. Triage does not write the item until each option has a `designs` entry (slug, label, file under `docs/design/page-item-<n>/`; `state`, `focus` and `drawn`, the drawn width, are optional), or the asker says in one line why an option has none; an option that combines others (a mix) may have none. Triage asks the asking session for the missing design files in the same turn. It never writes a no-picture card for an option, other than a mix, that has neither a design nor that one-line reason.
  Of the work, Triage keeps only the strategic work, and judgment stays with Triage: reading what the owner meant, rulings, routing, the question text, messages to lanes, the steps and the step closes. It hands the rest, the mundane process work, to agents (on their rows, with the ceiling of decision `agent-model-cap`), and it builds only as rule `roles-orchestrator-never-builds` allows:
  - Any read over a few files, such as the whole-roadmap review or the reads for an outbox item: one agent per read.
  - Any log or page scan: one agent per scan.
  - The proof for each close, and any other check: one agent per check.
  - Mundane process work, one agent per task. An agent can run the export, read PR states, and commit and push record files. Each of these is unmeasured. It also takes the page-copy sync, fetching and counting items, record file edits, handoff upkeep, reply drafts and filings.
  - Page reads through ArtifactData (get, list, query) go to agents. Page writes go to agents too: each applies a prepared file that Triage decides, pinned to the version read. An agent cannot send a message to a Desktop session (measured by Triage, Dec 11).
  - Unfiled answers: at each wake Triage counts the owner's saved answers with no later `filed` receipt (times parsed, not compared as text) and puts the count in the first line of its turn. Triage splits the filing across agents.
  - Routing audit: after each filing batch, one agent audit lists each saved answer, its owner and the transcript line of the message that carried it.
  - Claims: a claim about what a tool or agent can do is measured once, or marked unmeasured, before it goes to the owner.
  - Brief forms: a record-writer agent for each record write; a plain read-only Explore agent (no marker) for each read and scan; an Explore agent with `Audit:` as the first line of its brief only for an audit or a judgment of meaning, such as the proof for a close. An Agent spawn needs no `Prior work:` line: the guard adds the search hits to its brief. Before a lane start, a lane brief or a Workflow `agent()` build spawn, run `~/.claude/bin/item-search --prior-work <words>` and write the `Prior work:` line from its result (guard `spawn-searches-existing-builds`).
- **Batch runner.** A standing session. When a batch forms, it owns the integration batch (claude-settings decision `session-tiers`: only the batch runner owns a batch). It holds no grant of its own: it runs merges under the coordinator's grant. It merges each PR on its own green run, alone or in a batch by the situation (except a lane's own claude-settings PR, claude-settings ruling `own-lanes-merge-claude-settings-prs`). It also owns the CI waits, the merge
  tool runs and archiving lanes. It runs the merge tool on a machine that can run it. It archives the lane of each pull request it merged, once the PR reads MERGED, and each lane whose PR a replacement closed, never one that `keepSessions` names in `roadmap/live/live.json` on the record branch.
  The merge prints no lane list. For idle lanes it runs `merge --idle-lanes --live FILE` on a fresh live file, runs get_session on each listed lane, then archives it (decision `session-tiers`, Archive; ruling R46).
  It skips, and names in its report, each case that needs judgment: unpushed work, records on another head, a lane waiting on the owner. Archiving stays its own act. The coordinator archives the rest.
  In each wake it runs `merge --reviewed` once, with one `--root` per checkout of each repo in its `cs-repo:` tags, and
  opens or builds each batch the output names in that wake. It runs each `--confirm` in the foreground (see below). A foreground wait on one repo's CI held another repo's
  hand-offs for 1 h 16 min once (decision `session-tiers`, incident 2026-11-07). Batch steps are in skill `ci-hygiene`, step 8. The left-out list
  and `--confirm --express` are in the merge tool's usage.
  Where main has a merge queue, a `--confirm` needs a green run of the live head (a lane-lint PASS does not count) and only puts the PR in the queue: once the PR reads MERGED, it runs `merge <pr> --confirm` again for the after-merge steps. Before it joins a lane, it runs `merge --lane-lint <pr>` and refuses a red lane.
  The combine train is the "Batch runner's duty" bullet below. `merge/combine_train.py --build` builds the combined branch locally, merging the members in queue order into one first-parent chain; the runner pushes it and opens the draft PR. A dry fold pairs adjacent tips, 8 to 4 to 2 to 1 (`fold_batch`), which the build does not do. No bisect is built: `merge/` has none. The batch runner also runs the revert PR of a breaking merge.
  It merges no PR whose own run is red. It may merge onto a red main (owner ruling Q5 v). The red is the top lane: its first act is a rerun of the failed jobs, then the revert of the blamed merge or its fix if the rerun stays red (ruling `own-1015-a-rerun-first`, owner, 13:30 CST Dec 6, 2026; rule `git-red-main-reverts`). It merges nothing while main reads UNKNOWN.
  It merges nothing while a batch's CI run is in progress.
  The merge grant covers the merge act only. Green CI, a fresh review and the net-value rule (a part with negative net value does not land) still apply.
  It compacts in routine use. When it hands over to a successor, it writes a role handoff note (`templates/role-handoff.md`) in the record branch's `handoffs/` folder.
  It runs `merge <pr> --confirm --head <sha>` on the integration PR while it is a draft, with the head
  its CI ran on. That step rebuilds the
  records page and pushes it. A repo that lists the page in `.gitignore` has none to push (claude-settings does: CI writes its page to the `pages` branch). When the draft run of the pushed head shows, the batch runner marks
  the PR ready, so the branch is final at ready (claude-settings
  record `records-index-at-merge`). Then it runs `--confirm --head <sha>` again to merge, with the head
  the ready run ran on. Batches overlap. Once
  batch N's ready run starts, the batch runner builds batch N+1 on N's head at ready, as a PR on
  the same base, and runs it. N may merge while N+1's run goes on, because N+1's head contains
  N's. If N goes red, the batch runner rebuilds N+1 from the base without N, and N's lane is
  fixed in its own lane.
  When the repo holds a standing merge grant (claude-settings record `standing-merge-grant`), it
  batches each PR whose review log is done and whose session handed it in (decision `pr-ledger`), reading the list with `merge --reviewed` at its wake. It merges
  each PR on green, alone or as a batch's integration PR. It asks the owner for no merge. It prints the merge output on the
  terminal, never to a log only. A runner that merges a second checkout runs `~/.claude/bin/merge -C <checkout> <pr> --confirm`,
  never `cd X && merge`, and only when its own record names that checkout's repo (claude-settings record
  `merge-confirm-repo`). It runs the confirm in the foreground (Bash timeout up to 600000), never with
  `run_in_background`: a background call misses the allow rule and the auto-mode classifier refuses it. It dispatches no deferred step. Each CI or merge alarm wakes it, and it fixes the alarm or brings it to the coordinator (ruling R53). A red job wakes it at once (ruling R50). It runs its `batch runner, in this repo and in child repos` row of decision `agent-model-cap` (ruling R52).
  Its working state (merge queue order, folds and their members, gos, holds with their end events, archive pass) lives in one file on the record branch,
  `plans/runner-state.json` (decision `runner-state-on-record`). The runner cannot push to that branch: triage is its one writer. After each merge the runner sends triage one message with
  `mcp__claude-code-remote__send_message`: `RUNNER-STATE <owner/repo> v<N> after merge #<PR>`, then the whole file as JSON, with `version` one higher than the last. It reads triage's answer (the commit)
  before it starts the next merge; with no answer it sends again and tells the coordinator. At start and after each compaction it fetches the repo's record branch (`roadmap` by default: `git fetch origin roadmap`), then saves
  `git show origin/roadmap:plans/runner-state.json` to a file before any other act, and runs
  `python3 ~/.claude/skills/project-ops/scripts/check_runner_state.py recover <handoff> <file of git show origin/roadmap:plans/runner-state.json>`.
  In these commands `roadmap` is the default: a repo with another record branch uses its own.
  When that `git show` fails because the file is absent, there is no state yet: the runner builds v1 from `skills/project-ops/templates/runner-state.json`
  (it fills `repo`, `runner`, `writtenAt`, `afterMerge` and the lists) and sends it as `v1`; triage checks it with `--first`. Any other read error is unknown, never empty: the runner merges nothing and tells the coordinator.
  A committed version below its last sent one means that a merge is missing: it rebuilds that merge from main's log since the file's `afterMerge.commit`
  and sends the next version. Its handoff holds one pointer line and never the list, and before it ends a handoff it runs `python3 ~/.claude/skills/project-ops/scripts/check_runner_state.py handoff <file>`.
  Of the merge work, the runner keeps only the merge itself and the CI wait for it. The merge lock serializes the merge. It hands the rest of that work to agents (on their rows, with the ceiling of decision `agent-model-cap`), and it builds only as rule `roles-orchestrator-never-builds` allows:
  - Each PR close comes from the PR ledger's replaced lines (decision `pr-ledger`, read by `merge --reviewed`; the act is in decision `session-tiers`, archiving lanes), with its comment: one agent per close. A step close stays with triage.
  - It runs `merge --lane-lint <pr>` once per lane, all lanes in parallel, one agent per lane.
  - Long reads go to agents: `merge --reviewed --root`, and the job minutes of a run. The agent returns the verdict, never the stream.
  - Before each merge, and before each batch build where a repo still batches, one pre-flight agent per lane reads four things. The base is main. The draft `lane-touched-tests` run at the head is not failed or cancelled (`merge --lane-lint` reads it). The step row is done at the live head. No open PR is stacked on the lane's branch. The runner learns each refusal in one pass, never one build at a time.
  - The per-PR fix verifiers and the records start at once, in parallel, never one after another.
  - A build it started in the background is never waited on in the foreground. It ends its turn and sets a one-time check-in, so the next hand-off gets a turn. This holds for a background build's wait, not for `--confirm`, which stays foreground (record `merge-confirm-repo`).
- **Lane.** Runs one line of work, with its own builder and reviewer agents.
  It opens its draft PR early, runs `merge --lane-lint <pr>` (with `--touched-tests` when it touches tests),
  posts the review record, then hands in to the batch runner (decision `session-tiers`). It ends with the
  four-point check, commits its handoff to `roadmap/outbox/<slug>-handoff.md` and tags itself archive-ready
  (ruling R46). When its step is done, it also gives its step lease back (the give-back line in its brief, decision
  `lease`). The owner never reads a lane: it sends each owner act and question to its parent with the
  exact line. It ends with no step still doing under its id. It marks each part that is ruled but not built "ruled, not built".
  It reports up to the coordinator. Work that needs a local machine is a lane whose brief
  names the machine. It may drive a Remote Control session on the owner's machine.
- **Arbiter.** A standing session and a decider only. It ranks below the owner in its repo. It makes rulings
  and grants, each marked as its own, for its own repo only. The coordinator starts it only on the owner's grant,
  such as the words "spawn arbiter", for a long run the owner does not want to sit through. It may start only
  read-only agents (Explore, refuter), to gather evidence. It builds nothing, starts no lanes and grants no Opus.
  Batch checks go to the batch runner. It compacts in place. Each ruling it makes goes to the page writer, which
  adds a closed item with an Overturn choice (decision `session-tiers`, Arbiter).
- **Consultant.** A session the owner starts on demand, in claude-settings. The consultant is not a tier: the owner starts
  it, and no coordinator sets its tag. The guard reads the tag `cs-build:consultant`. It talks with the owner, to help the owner decide the topic its brief names, and runs read-only audits. It sends an item-by-item loop to one read-only Explore for the whole list (claude-settings decision `session-tiers`, Delegation duties). It keeps one plan file, rewritten in place. It sends
  each ruling to triage. A finding about another repo goes to that repo's triage. It builds what the owner asks of it and
  merges pull requests under the standing merge role, any ready one and a draft only its own. Its rulings count with the owner's authority, but they are not owner rulings: each is marked `consultant, <ISO date> <time> CST: <plain statement>`, never `owner` (decision `session-tiers`, Consultant). It ends when its plan lands. The name
  "advisor" is not used, since the built-in advisor (`advisorModel`) has it (decision `session-tiers`, Consultant).
- **Batch runner's duty: a rolling combine train, by the situation.** In every repo, the batch runner combines when the situation calls for it (the owner's 10:23 CST Nov 20 ruling: the first ready item in CI and lint goes alone, and a backlog combines in parallel pairs, 8>4>2>1, when the batch verdict says so; no fixed count, owner 15:27 CST Nov 25, relayed; the batch verdict, `combine_train.batch_verdict`, decides, and an unknown measure goes alone). This record's reading of the 10:23 ruling: it supersedes the switch gate of ruling `own-826-a-now-build-b`. Ruled, not in force or built; both routes stay, picked by speed per situation
  (claude-settings decision `session-tiers`, the session roles decision, bullet "Rolling combine train": the levels L1 to L4, what is
  frozen, what keeps folding, what a fold owes, the pre-merge reads and the fold checks (both relayed, not checked), and the per-batch report numbers).

When the owner names the wrong session, or brings work that belongs to another session, the session
says in one line whose job it is, then routes it.

## Rotation of standing sessions

Standing sessions compact in routine use, and none is replaced routinely: triage, the batch runner and the arbiter compact. Never wait for the owner to notice a stale one.

The coordinator itself does not rotate. It writes its own handoffs and compacts in place. The coordinator
never hands its own sessions to a successor: a session may refuse a new coordinator as not its
parent, or miss a message while busy.

- At each wake, the coordinator reads each standing session's use from `get_session`:
  `external_metadata.context_usage` (`used_tokens` of `max_tokens`). A reading of 0, or none,
  is no reading, and the use is unknown. No session reports its own tally (owner, 2026-11-02 15:40 CST).
- A standing session runs until autocompact. The coordinator rotates one only when it goes stale
  or breaks. A session breaks when it slips: a re-asked question, a reply that contradicts the
  roadmap, or a missed ruling (claude-settings decision `session-tiers`, owner, 2026-11-01 17:56 CST).
- On a rotation, in this order. The coordinator tells the session to rotate.
  1. The old session stops watching each page its role owns (the repo's one page, the project's
     waiting page): `ArtifactComments` action `watch` with `on: false` and the page URL. It notes
     the time from `~/.claude/bin/now-central --full`, then answers each comment still open at that time on those pages. From step 1 to
     step 5, `writer` in `meta/page` still names the old writer, and no writer watches the page.
     Asks sent then reach the new writer through its step-5 catch-up read and its first-turn read
     of `asks/`.
  2. It drains its work in flight: it starts nothing new, and ends or hands over each wait it holds.
  3. It writes the hand-off file, `handoffs/<role>-<date>.md` on the record branch, from
     `role-handoff.md`, with that time. The file names each wait it handed over, the home of
     the open waiting-page items (the items collection, by URL, never each item), and each page to watch. It runs
     `python3 ~/.claude/skills/project-ops/scripts/check_handoff.py <file>` on the file and
     fixes each problem before the successor starts. It then gives back its hat lease (`lease give <hat>`), so the successor can take it.
  4. The coordinator archives the old session, then the coordinator starts the successor from the hand-off file
     and sends triage the new id in the same turn. The successor takes its hat lease (`lease take <hat>`) at its
     start. If the take reads `held` (the dead holder never gave back its lease), the coordinator asks the owner to
     lift it (`lease lift <hat>`): only give back or the owner's lift ends a standing lease. No roster row is written;
     the roster is the leases. The coordinator sends no broadcast. Sessions read the roster.
  5. The successor watches each page at once (`ArtifactComments` action `watch`, on each `Watch:` URL),
     before any other act. It reads each page's comments since the time in the hand-off file.
     It rewrites `owner` on each inherited open item to itself. An item's `owner` is the session
     that reads the answer, so an item left with the old `owner` gets no reader. If it takes over
     the writer role, it also sets `writer` in `meta/page` to its own session title, as the roster
     gives it. It reads `meta/page` first, then updates `writer` pinned with `if_version`
     (`ArtifactData`). In a repo whose extras file holds the `page-writer` key with a session id, it also updates that
     key to its own session id; a key of `none` stays. The key sits in a committed file, so the update goes in a PR. For each
     ask with no `reply` whose `owner` is the old writer, it reads the
     ask, then updates `owner` to itself, pinned with `if_version`. Only the incoming writer writes
     `writer`, since the outgoing one is archived at step 4.

## Autopilot

- Never wait on the owner. A step that needs the owner's answer gets a note line
  `Deferred (owner, <date>): <why>`, and waits. All other work runs, in roadmap order.
- A lane that hits a question for the owner parks that part, and goes on.
- A lane posts its review log on its PR after each round (claude-settings record
  `pr-review-record`). Once its review passes, the lane messages the active batch runner (decision `pr-ledger`). The lane first runs `merge --lane-lint <pr>`. The batch
  runner runs it again on each lane head before the join, and refuses a red lane (claude-settings record
  `lanes-run-no-full-ci-job`). A lane never rebases onto main. A lane marks its own draft PR ready after its review, and again after any return to draft, with `merge --role lane --step <slug> <pr> --ready` (claude-settings decision `draft-until-reviewed`, ruling Q2, owner, 12:58 CST Nov 16, as changed by owner, 13:06 CST Nov 20: the PR merges on whichever proof of its head arrives first, a green `all-jobs-passed` rollup or a local lane-lint PASS). A lane may merge a ready PR with the merge tool, under every merge check, its own or another session's (claude-settings ruling `own-lanes-merge-claude-settings-prs`, widened by the owner's "everyone merges", 2026-11-16 12:58 CST, and by "any PR, correct.", 2026-12-17 13:01 CST). In a cloud session the merge tool builds the lane role, and takes a lane's confirm, only in the claude-settings repo today (`LANE_MERGE_REPO`). There, a PR that is not the lane's own also needs green checks on its head, and past docs a passing review log. The lane's ready mark stays on its own PR. Other repos are not built: there the merge tool refuses a lane's confirm, and the batch runner merges the lane's PR. On a local machine, `--confirm` and `--ready` check neither the repo nor the own-PR limit. After a batch merges, a handed-in PR that conflicts with the new main gets one main merge by its lane (step `post-batch-conflict-merge`; whether a review of only the resolved hunks suffices is the owner's open item 651).
- A record that files an owner ruling gets a round 1 review before it merges. Round 1 checks two things only (claude-settings decision `docs-only-prs-skip-review`).
- Nobody pushes to a PR's head once a done review log is posted for that head, until the merge
  result is back. The exception is the fix that a FAIL round calls for, such as the round-1 fix, which reads
  done on a PASS fix verifier (claude-settings record
  `pr-review-record`). That push makes the record stale, so the lane posts a new review log for the
  new head. When the repo holds a standing merge grant, the batch runner merges under it. The owner is
  not asked.
- The watcher wakes a session on red or green. It covers the run after `gh pr ready`, a draft create or a push to a draft, except a run whose call starts no watch (a failed call is one), and in a local or desktop session a covered run needs no check-in. Fallback: one-time check-in, never past 55 minutes. Set it at the run's expected end for a run the watcher does not cover, after an unknown verdict, after an app restart and in a cloud session. Set one after each red job too.
- Stall check: at each wake, a standing session asks whether any lane, PR or batch moved since its last
  turn. When none moved and work is ready, it finds why and acts, or tells the owner what blocks it.
  A turn that ends waiting on a named event sets a one-time check-in for that event. It sets the next one only when a new named event arrives, such as a red job, never on a wake from anything else.
- A check-in's message names the home of each list it reads (a page collection, a roadmap ref, a git
  ref or a GitHub query), never a copy.

## Filing

- A message can hold a ruling, a finding, a new step, a debt or a note. File it in the same turn,
  and tell the owner in one line where it went.
- Only triage writes new steps, merges, order and closes. Another session sends the item to triage,
  with the owner's message attached.
- Owner feedback about another repo goes to that repo's triage, with the owner's message attached
  (decision owner-feedback-inbox, one feedback inbox per repo).
- A session rewrites the note, status and brief of a step it works on.
- The roadmap is a current record, not a log. Rewrite a note to what is true now. Keep each ruling
  as one dated line.
- A new or moved step near the top gets the line `Placed ahead of <step> (triage, <date>): <why>`.
- Pull right before each write.

## Messages between sessions

- Send a message at once in two cases: work is blocked (a PR held, a lane stopped), or the owner
  asked for something to be passed on.
- The git mailbox carries a message: `mail send`, with `mail wait` as the doorbell (skill `waiting-page`,
  `reference/routing-and-sessions.md`; decision `session-messages`).
- Send non-urgent notes, findings and filing requests to the outbox: `roadmap/outbox/<session-slug>.md`
  on the record branch. Each session keeps one file and rewrites it to hold only what is unfiled. A session's own handoff (`~/.claude/handoffs/<session_id>.md`) stays outside git. A lane's pushed handoff is a second file, `roadmap/outbox/<slug>-handoff.md`.
- Triage reads the outbox at each wake, files each item, and removes what it filed. A `*-handoff.md` file is the exception: it stays as the reference for an archived session (ruling R46).
- The session that owns a waiting item reads its answer. Nobody relays it. Skill `waiting-page`
  holds the protocol.
- A session re-reads the roster right before it sends to a standing session.

## Briefs

- A brief for a lane or a local session goes in `briefs/<step>-<slug>.md` on the record branch,
  built by `scripts/brief_from_step.py <step>` from the step file and the rulings that name it. The tool fills
  `brief.md`'s fixed sections and leaves the Grant, Base, Topic, Fences, files and done-check markers for the coordinator.
  Its full text also goes in the step's `ask` field.
- When a ruling changes a step, update the brief file and the `ask` copy in the same turn.

## Portability

Every process built here gets an explicit call: port it to the other repos, yes or no, and why.
The call is a judgment, never automatic, and never skipped.
