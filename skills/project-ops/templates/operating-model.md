# Operating model

Paste this into the project instructions. Replace each `<placeholder>`. The roster is not pasted: it is derived from the hat leases
(`roster.md` is its form; decision `lease`, owner pick 15:41 CST Dec 11, 2026).

## Session tiers

A spawner is a session that starts its own agents. Each session role is a set of jobs, worn as a hat.

- **Coordinator.** One per repo. When the owner asks it for a standing build, it picks coordinator from that request and says the pick in one line before it starts. It starts other sessions. Any session that loads the start-lane mod may also start one (decision `start-lane-mod`). The coordinator starts
  triage before any lane. It holds lane state
  and writes each lane brief. It starts each lane in roadmap order, with `~/.claude/bin/lane-start`, which prints
  the start's fields (the helper holds the model, effort and title). Its whole brief is the first prompt, and it opens with the Grant line. It talks with the owner. Before a fix lane for a red CI case, it runs
  `~/.claude/bin/merge --touches --run <run id>` and reads each open PR named (decision `session-tiers`, "Who starts which session"). On a local session, the load
  brake, not a number, decides how many lanes run at once. The coordinator compacts in place, does not rotate and has no successor. It rotates a standing session only when that session goes stale or breaks ("Rotation of standing sessions" below).
  It archives each finished session it started at its next wake, once it has read the report (ruling R46), and each pull-request lane it started once its PR has merged or closed (decision `session-tiers`, Archive). To each lane that triage flags, it sends one line: reply if you are stuck and nobody picked it up (ruling R56 point 3).
  End the turn with no reply on an ack-only note.
  A note from triage that asks for one send is done in the wake that brings it; the reply carries the result, with no ack first.
  At each landing, add `[closed]` to that work's `[task]` and `[standing]` lines, and to its `[ruling]` line once the ruling's record is on main; a `[note]` needs a tracked home first.
  The arbiter is a separate role that holds a repo's ruling and grant voice (decision `session-tiers`, Arbiter).
  No session sets a tag (decision `session-tiers`, No session tags). A standing session (coordinator, triage or consultant) proves its role, and is found, by the lease of its hat, taken with `lease take <hat>` at start and after each resume, local or cloud (ruling 992a).
  The consultant is not a tier: the owner starts it.
  A lane takes the lease `step-<step id>` with its one topic, and one more lease for each step it adds, so triage can see each step is live.
  The coordinator plans, briefs, verifies and reports, and builds only as rule `roles-orchestrator-never-builds` allows. It builds what the owner asks of it, with no line cap, and lands it on main. Of the work, it keeps only lane state, the briefs and the talk with the owner. It hands the rest to agents (on their rows, with the ceiling of decision `agent-model-cap`):
  - Any read over a few files, such as a red-run read or each `merge --touches` read of an open PR: one agent per read.
  - Any log or page scan: one agent per scan.
  - Any check, and each audit: one agent per check.
  - Brief forms: `~/.claude/bin/roadmap-write` for a step or a ruling, else a builder agent, since a record-writer writes Markdown alone; a plain read-only Explore agent (no marker) for each read and scan; an Explore agent with `Audit:` as the first line of its brief only for an audit or a judgment of meaning, such as the proof for a close. An Agent spawn needs no `Prior work:` line: the guard adds the search hits to its brief. Before a lane start, a lane brief or a Workflow `agent()` build spawn, run `~/.claude/bin/item-search --prior-work <words>` and write the `Prior work:` line from its result (guard `spawn-searches-existing-builds`).
  Ad hoc lane. When the owner asks for a lane that has no step yet, the coordinator sends the new step to triage first, with the owner's words attached (Filing: only triage writes steps; owner, 2026-12-06 17:48 CST, typed in the question box). Then it starts the lane with `~/.claude/bin/lane-start`. If the app refuses a `start_session` call on a turn the owner did not type, the coordinator proposes the start card to the owner with `source_branch` and `branch_name` set. It never falls back to a start without them (decision `lanes-start-as-agents`; incident 2026-11-02 11:18 CST, three cards dropped both).
  It merges any ready pull request under the standing merge grant. It merges a draft only if the draft is its own (decision `standing-merge-grant`; ruling `own-tiny-fixes-b`). It runs no `merge --role` call. Each lane merges its own PR, and a session batches only PRs it opened. The owner grants and withdraws the standing merge grant. A standing grant from the owner lands in the repo's CLAUDE.md or the merge tool's config.
  It starts an arbiter only on the owner's grant. It does not start a consultant; the owner does. It may talk to another coordinator to share a scarce machine, such as an iPhone simulator under load. It writes lane briefs as "Briefs" below says.
  A coordinator's work in another repo is compliance only, by handoff or by its own lane PR in that repo
  (claude-settings decision `session-tiers`, the session roles decision, bullet "A coordinator in another repo"). Before it acts,
  it checks whether that repo has an active coordinator: `~/.claude/bin/lease show coordinator --repo-dir <a checkout of that repo>`
  names the holder. `get_session` on the lease's `local` id, or on the holder when the lease shows no `local` id, tells whether it still runs; a read that fails is unknown, never "none". If the other repo has an active coordinator, it coordinates with that coordinator.
  If none is active, it proceeds. It does not wait for a reply.
- **Triage.** A standing session. It writes the roadmap. Only triage writes a new step, merges two steps, changes the work order, or closes a step. It never marks the repo rolled out.
  At each wake it reads the outbox, `roadmap/outbox/` ("Messages between sessions" below), and files by "Filing" below.
  The record branch, which holds the roadmap, the briefs and the role handoff notes, is never merged into main. Triage is its only writer: a guard refuses a push to it from any other session. Triage's main session does not push it by hand either: it writes by `~/.claude/bin/roadmap-write` or by an agent.
  Triage finds parallel work for the coordinator to start and sends it the ready list.
  Triage compacts in routine use. When it hands over to a successor, it writes a role handoff note (`templates/role-handoff.md`) in the record branch's `handoffs/` folder.
  The page writer is whoever holds `lease/triage` (decision `lease`, "The page writer holds the triage lease"). The standing triage session keeps it. A lane takes `lease/triage` only when no Triage runs; in a run with one lane, the lane wears triage's hat and writes the page.
  A lane sends its question to its parent in the same turn. Triage files a lane's question on the page (skill `waiting-page`).
  At triage start, when the repo has no waiting page, triage makes it, with no separate grant: the coordinator and triage setup is the grant (skill
  `waiting-page`, "Make a repo's page").
  At each publish, triage builds the roadmap block from the head of the record branch, with `--block`
  and `--live`. The `--live` file carries a `sessions` key: each `list_sessions` row (every page) with
  `id`, `session_status`, `tags` and `title`. The roadmap build script reads it to list steps in progress with no live lane.
  Each pull row carries `createdAt`. Only the joint line (`stale_draft_pull`) in the roadmap build script reads it.
  Each pull row also carries `held` (true when
  a hold list names the pull; no role keeps one now) and `reviewLog` (true when the pull has a posted review log),
  JSON bools, omitted when false or unknown. Each item row carries
  `lane` when the page item has one, so the build can list an item whose lane is gone.
  The `--live` file also carries `landedPulls`: each pull request closed in the last 14 days whose base is the default
  branch (`number`, `branch`, `head`, `merged`, `title` and `mergedAt` on a merged pull, and `replacedBy` on a pull the tool closed as replaced). The build marks a step landed from it when no `Step:` trailer is on main.
  At each publish, triage also clears each `stalled step:` line that the build prints (the build exits 1 on one). A
  step with no live lane and no open PR becomes `todo` or `done`, or gets a `paused` field that says who decides. An item
  is re-routed or closed. When triage marks a step `done`, its note gets the line
  `Done check green on main: <PR or commit>`, naming where the done check went green. The ref is `#N`, `PR N`,
  a pull or commit URL, or a commit hash. With no such proof, the step stays open, not `done`.
  Triage does not end its wake while such a line prints: the Stop hook (`lint/report_guard.py`)
  refuses to end a turn while the newest build output in the transcript has one. A second Stop is released only when
  the report's Input Needed section names every stalled step id and item number, which escalates it to the coordinator.
  Triage splices the block into the repo's one page and publishes it (skill `roadmap`). Triage reviews the whole roadmap at each batch merge and when the owner
  asks. At each review, triage reads standing sessions' `Recovered:` lines, counts their `Handoff gave:` lines, and brings the no-limit
  rotation ruling (claude-settings decision `session-tiers`) back to the owner if losses repeat.
  Triage also writes the rulings store, one file per owner ruling. It states each ruling once, in plain words with its date. Plain words are preferred over a quote. For a grant, it keeps his exact words (decision `cull-rules`; ruling R59,
  a ruling governs at once; `lint/ruled_store.py` checks the store).
  It closes the build's stale drafts once, then at each batch (decision `stalled-steps`; step
  `stale-draft-joint-pass`).
  It flags to the coordinator each lane whose step another step waits on, or that is on the express list (R55).
  It flags such a lane only when the lane has sent no report or message since the last read (rulings R54 and R56 points 1 and 2). It writes each Opus grant on the step.
  Look rule. A question about how something looks gets `look: true` on its page item. Triage does not write the item until each option has a `designs` entry (slug, label, file under `docs/design/page-item-<n>/`, and the pushed `commit` that holds it; `state`, `focus` and `drawn`, the drawn width, are optional), or the asker says in one line why an option has none; an option that combines others (a mix) may have none. Triage asks the asking session for the missing design files in the same turn. It never writes a no-picture card for an option, other than a mix, that has neither a design nor that one-line reason.
  Of the work, Triage keeps only the strategic work, and judgment stays with Triage: reading what the owner meant, rulings, routing, the question text, messages to lanes, the steps and the step closes. It hands the rest, the mundane process work, to agents (on their rows, with the ceiling of decision `agent-model-cap`), and it builds only as rule `roles-orchestrator-never-builds` allows:
  - Any read over a few files, such as the whole-roadmap review or the reads for an outbox item: one agent per read.
  - Any log or page scan: one agent per scan.
  - The proof for each close, and any other check: one agent per check.
  - Mundane process work, one agent per task. An agent can run the export, read PR states, and commit and push record files that `roadmap-write` has no verb for. Each of these is unmeasured. It also takes the page-copy sync, fetching and counting items, record file edits, handoff upkeep, reply drafts and filings.
  - Page reads through ArtifactData (get, list, query) go to agents. On a moved repo the reads are git reads and the writes are store writes: the table in skill waiting-page, "On a moved repo: git in place of ArtifactData". Page writes go to agents too: each applies a prepared file that Triage decides, pinned to the version read. An agent cannot send a message to a Desktop session (measured by Triage, Dec 11).
  - Unfiled answers: at each wake Triage counts the owner's saved answers with no later `filed` receipt (times parsed, not compared as text) and puts the count in the first line of its turn. Triage splits the filing across agents.
  - Routing audit: after each filing batch, one agent audit lists each saved answer, its owner and the transcript line of the message that carried it.
  - Claims: a claim about what a tool or agent can do is measured once, or marked unmeasured, before it goes to the owner.
  - Brief forms: `~/.claude/bin/roadmap-write` for a step or a ruling, else a builder agent, since a record-writer writes Markdown alone; a plain read-only Explore agent (no marker) for each read and scan; an Explore agent with `Audit:` as the first line of its brief only for an audit or a judgment of meaning, such as the proof for a close. An Agent spawn needs no `Prior work:` line: the guard adds the search hits to its brief. Before a lane start, a lane brief or a Workflow `agent()` build spawn, run `~/.claude/bin/item-search --prior-work <words>` and write the `Prior work:` line from its result (guard `spawn-searches-existing-builds`).
- **Lane.** Runs one line of work, with its own builder and reviewer agents.
  It opens its draft PR early, runs `merge --lane-lint <pr>` (with `--touched-tests` when it touches tests;
  a cloud lane reads its PR's CI run instead, where CI can prove the head),
  posts the review record, then merges its own PR (decision `session-tiers`, merge path). Where the merge tool refuses its confirm, a local
  session or the repo's coordinator, triage or consultant merges it. It ends with the
  four-point check, commits its handoff to `roadmap/outbox/<slug>-handoff.md`, whose first line names its own session id, and says `archive-ready` in its last report
  (ruling R46). When its step is done, it also gives its step lease back (the give-back line in its brief, decision
  `lease`). The owner never reads a lane: it sends each owner act and question to its parent with the
  exact line. It ends with no step still doing under its id. It marks each part that is ruled but not built "ruled, not built".
  To pass a pull request to another session, it pushes its last commit, gives back `pr-<N>` if it holds it, runs
  `lease take pr-<N> --holder <the taker's id>`, then sends the mail (decision `lease`). It runs `lease` in a checkout of the
  pull request's own repo, or names it with `--repo-dir`.
  It reports up to the coordinator. Work that needs a local machine is a lane whose brief
  names the machine. It may drive a Remote Control session on the owner's machine.
- **Arbiter.** A standing session and a decider only. It ranks below the owner in its repo. It makes rulings
  and grants, each marked as its own, for its own repo only. The coordinator starts it only on the owner's grant,
  such as the words "spawn arbiter", for a long run the owner does not want to sit through. The arbiter may start only
  read-only agents (Explore, refuter), to gather evidence. It builds nothing, starts no lanes and grants no Opus.
  It compacts in place. Each ruling it makes goes to the page writer, which
  adds a closed item with an Overturn choice (decision `session-tiers`, Arbiter).
- **Consultant.** A session the owner starts on demand, in claude-settings. The consultant is not a tier: the owner starts
  it. It talks with the owner, to help the owner decide the topic its brief names, and runs read-only audits. It sends an item-by-item loop to one read-only Explore for the whole list (claude-settings decision `session-tiers`, Delegation duties). It keeps one plan file, rewritten in place. It sends
  each ruling to triage. A finding about another repo goes to that repo's triage. It builds what the owner asks of it. It
  merges pull requests under the standing merge role: any ready one, and a draft only if the draft is its own. Its rulings count with the owner's authority, but they are not owner rulings: each is marked `consultant, <ISO date> <time> CST: <plain statement>`, never `owner` (decision `session-tiers`, Consultant). It ends when its plan lands. The name
  "advisor" is not used, since the built-in advisor had it (decision `session-tiers`, Consultant).
- **Batching, by the situation.** A session batches only its own pull requests (claude-settings decision `session-tiers`, "Merge duties"). The first ready item goes alone, and a backlog combines when the batch verdict says so (the owner's 10:23 CST Nov 20 ruling; no fixed count, owner 15:27 CST Nov 25, relayed; the batch verdict, `combine_train.batch_verdict`, decides, and an unknown measure goes alone). `merge/combine_train.py --build --own` builds the batch. A batch whose run is red drops the member that broke it (skill `ci-hygiene`, step 8). No session batches across sessions.

When the owner names the wrong session, or brings work that belongs to another session, the session
says in one line whose job it is, then routes it.

## Rotation of standing sessions

Standing sessions compact in routine use, and none is replaced routinely: triage and the arbiter compact. Never wait for the owner to notice a stale one.

The coordinator itself does not rotate. It writes its own handoffs and compacts in place. The coordinator
never hands its own sessions to a successor: a session may refuse a new coordinator as not its
parent, or miss a message while busy.

- At each wake, the coordinator reads each standing session's use from `get_session`:
  `external_metadata.context_usage` (`used_tokens` of `max_tokens`). A reading of 0, or none,
  is no reading, and the use is unknown. No session reports its own tally (owner, 2026-11-02 15:40 CST).
- A standing session runs until autocompact. The coordinator rotates one only when it goes stale
  or breaks. A session breaks when it slips: a re-asked question, a reply that contradicts the
  roadmap, or a missed ruling (claude-settings decision `session-tiers`, owner, 2026-11-01 17:56 CST).
- On a rotation, the steps run in this order. The coordinator tells the session to rotate.
  1. The old session stops watching each page its role owns (the repo's one page, the project's
     waiting page): `ArtifactComments` action `watch` with `on: false` and the page URL. It notes
     the time from `~/.claude/bin/now-central --full`, then answers each comment still open at that time on those pages. From step 1 to
     step 5, `writer` in `meta/page` still names the old writer, and no writer watches the page.
     Asks sent in that time reach the new writer through its step-5 catch-up read and its first-turn read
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

On a moved repo (`waiting/meta/page.json` on the record branch holds `hosted: true`), there is no page to watch. Steps 1 and 5 skip the watch and the comment read. The successor reads the store since the time in the hand-off file: `waiting/answers` and `waiting/asks` on `origin/roadmap`, read as the table in skill waiting-page, "On a moved repo: git in place of ArtifactData" says. Answers arrive as mail, so it reads its mail with `mail read --addr repo/<owner>-<repo>` and, with no git-mail mod, keeps `mail wait --also repo/<owner>-<repo>` running (with the mod it starts none). A plain `mail wait` does not hear the page's address. It rewrites `owner` on each inherited open item, and on each ask with no `reply` whose `owner` is the old writer, in one `store_write.py` batch at the `--tip` it read. The writer is the holder of `lease/triage`: the successor takes that lease at its start, and sets no `writer` in `meta/page`. Where the repo has a `page-writer` key, it updates that key in a PR, as above.

## Autopilot

- Never wait on the owner. A step that needs the owner's answer gets a note line
  `Deferred (owner, <date>): <why>`, and waits. All other work runs, in roadmap order.
- A lane that hits a question for the owner parks that part, and goes on.
- A lane posts its review log on its PR after each round (claude-settings record
  `pr-review-record`). Before it merges, the lane runs `merge --lane-lint <pr>` (claude-settings record
  `lanes-run-no-full-ci-job`). A cloud lane reads its PR's CI run instead, where CI can prove the head. A lane never rebases onto main. A lane marks its own draft PR ready after its review, and again after any return to draft, with `merge --role lane --step <slug> <pr> --ready` (claude-settings decision `draft-until-reviewed`, ruling Q2, owner, 12:58 CST Nov 16, as changed by owner, 13:06 CST Nov 20: the PR merges on whichever proof of its head arrives first, a green `all-jobs-passed` rollup or a local lane-lint PASS). A lane may merge a ready PR, its own or another session's, with the merge tool, under every merge check (claude-settings ruling `own-lanes-merge-claude-settings-prs`, widened by the owner's "everyone merges", 2026-11-16 12:58 CST, and by "any PR, correct.", 2026-12-17 13:01 CST). In a cloud session the merge tool takes a lane's confirm in claude-settings and in each listed repo of the owner's (claude-settings decision `merge-confirm-repo`). In claude-settings, a PR that is not the lane's own also needs green checks on its head, and past docs a passing review log. The lane's ready mark stays on its own PR. In another listed repo a lane merges only its own step branch's PR, from a checkout on that branch. In a repo the child list does not name, a local session or the repo's coordinator, triage or consultant merges the lane's PR. On a local machine, `--confirm` and `--ready` check neither the repo nor the own-PR limit. After a batch merges, a handed-in PR that conflicts with the new main gets one main merge by its lane (step `post-batch-conflict-merge`; whether a review of only the resolved hunks suffices is the owner's open item 651).
- A record that files an owner ruling gets a round 1 review before it merges. Round 1 checks two things only (claude-settings decision `docs-only-prs-skip-review`).
- Nobody pushes to a PR's head once a done review log is posted for that head, until the merge
  result is back. The exception is the fix that a FAIL round calls for, such as the round-1 fix, which reads
  done on a PASS fix verifier (claude-settings record
  `pr-review-record`). That push makes the record stale, so the lane posts a new review log for the
  new head. When the repo holds a standing merge grant, the merge runs under it. The owner is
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
- Only triage writes new steps, merges steps, changes the work order and closes steps. Another session sends the item to triage,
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
- Mail meant for a role goes to `repo/<owner>-<repo>/<role>`, so the next holder of its lease reads it too. Before you give a
  hat back, send there what the next holder needs from your own mail.
- The git mailbox carries a message: `mail send`, with `mail wait` or the git-mail mod as the doorbell (skill `waiting-page`,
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
  The brief's full text also goes in the step's `ask` field.
- When a ruling changes a step, update the brief file and the `ask` copy in the same turn.

## Portability

Every process built here gets an explicit call: port it to the other repos, yes or no, and why.
The call is a judgment, never automatic, and never skipped.
