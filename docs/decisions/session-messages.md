# Messages to and from sessions, in a form any harness can carry

Kind: build
Plan: docs/decisions/session-messages.md#build-in-work-order (all)

Status: draft until build step 2 and the 20-message trial run. Q1 to Q4, page item 153 (the mailbox ruling) and page item 308 (the store) are answered.
The mailbox build is on main: PR #1371 merged 2026-11-08 inside batch-65g (PR #2236). Follow-up PR #2484 merged 2026-11-10 in batch 71.
A Windows round trip passed (request 8933ab505319 to the cloud, reply
7292c549f4ee, both taken, 11:52 CST Nov 12; record: branch roadmap, commit b21c5d3dc). Cloud works for the owner's account; ssemwal-cdc is unmeasured.
`MAILBOX_REPO` has a settings.json `env` default, set by the owner's ruling (page item 556 a, 2026-11-12 12:04 CST), not by
measurement. A session with an address reads mail at turn start. A failed read prints "mail unknown: <reason>". A session
with no address, or a store with no mail ref, prints nothing (the store case has a test; the no-address case is read from the code only). A Mac is not held: its round trip passed 1 of 1 (mail 4d31137fd16c Mac to cloud, 71c5f84d64a8 cloud to Mac, 20:30 CST Nov 12; record: branch roadmap, commit e86503c2a). `HELD_PLATFORMS` in `hooks/mail.py` is empty; a platform listed there prints nothing at turn start and `mail` exits 2 unless `MAILBOX_HOLD_OFF=1`. The refusal text names no variable. A local Linux session is not held and is unmeasured.
The 20-message trial (step 5) is still open.

## Ruling

Owner asks ask-mw5b3m9hl0 (2026-11-06 12:27 CST) and ask-mw5a0ekdlv (11:56 CST). Roadmap steps
session-messaging-plan and peer-message-turn-cap.

## One route (owner, 2026-11-10 09:33 CST)

Ruling: every message between sessions goes through the git mailbox, cloud to cloud included.
The doorbell is a background `mail wait` (owner, 2026-11-12 14:17 CST, "I'm okay with A for Q1"; section "The doorbell: mail wait"). A session with the git-mail mod has the mod as its doorbell instead (same section). The owner rejected a `send_message` doorbell and a trusted-device route at 14:14 CST: a cloud-only doorbell would not reach every device.
The mailbox is read at turn start, and the doorbell wakes an idle session.
The design is device-neutral (owner, 2026-11-10 09:34 CST, "the device shouldn't matter"): local sessions are addressed `pc/<host>/<owner>-<repo>/<session id>` on any Mac or Windows computer.
Local-computer checks: measured on a Mac only; the mail round trip alone is also measured on Windows (11:52 CST Nov 12), and the other Windows checks are unmeasured.

Why:

- A `send_message` that shows "delivered" is not a read.
- It leaves no copy.
- It differs from local `SendMessage`.
- Cloud to the owner's computer is refused (`elevated_session_untrusted_device`).

Wake routes under study. All unmeasured.

- (a) Doorbell (open, see above): `mail send` also fires a short `send_message`. Works cloud to cloud. Cloud to the owner's computer is refused.
- (b) One long-lived pull request per session in swlshiv/session-mailbox. Each message is also a
  comment. The receiver subscribes with `subscribe_pr_activity` (the tool that watches PR activity).
- (c) A GitHub webhook to a session's `watch_url`. Likely blocked: the signing secret is sealed to the
  artifact service.
- Mac or Windows: no known wake route.

Home of the measurement: roadmap step `mailbox-wake-routes` (the wake-route measurement, filed by triage).

State: a question goes by `mail send` first (`hooks/session_start.sh` `mail_line`, the pick guard's refusal). Lane briefs stay on `send_message`.
Timed check-ins: Q4, see its bullet.

## Receipt

Ruling: owner, 13:26 CST Dec 26, 2026: "ensures that git messaging has the same blockers our send message native to claude has in that it needs to be verified that message was received before you just claim the message was sent".

- Receipt is a take: the file sits under `done/`. A read writes nothing, so it proves nothing.
- `mail send` prints `sent <id> to <addr>`, which proves a push only. `mail status <id>` prints `<id> open`, `<id> taken <time> by <addr>` or `<id> unknown` (exit 1). A mail that its own sender took prints `<id> self-taken <time> by <addr>`.
- Before the take, a session claims only "sent, not yet received". It never says the other session has it or that work waits on it.
- The report guard (`mail_claim_problem`) refuses such a claim about a mail the turn sent, until a `mail status` result shows `taken` or the claim's own sentence says it is not yet received. A claim in a later turn is not judged.
- `stale_pages.py --delivered-to` records a mail id only once it is taken.
- A question a session mails counts as asked (owner, page item 1426, option a, closed 15:48 CST Dec 27, 2026).
- A feedback duty counts a mail at `sent`: the lane's reading, not the ruling. A take needs the other session to wake, so the sender could not clear its own duty.
- A consult counts a mail to the consultant, at its lease id or at this repo's role address `repo/<owner>-<repo>/consultant`, only once a `mail status` result shows it taken: the lane's reading, not the ruling. An answer needs a reader, so a take by the sender's own address does not count. A refuter run still clears that duty.
- A send counts when its shell call did not fail, is from no sidechain, and its result holds the `sent <id> to <addr>` line (`lint/_transcript.py` `mail_sends`, the one reader). The line alone gives the address.
- Feedback duties take a mail where they take a delivered `send_message`, with the same content test on the body. The body is the stored mail's (`hooks/mail.py` `stored_body`), never the command or its file. `mail send` moves the local cache's mail ref to its own commit, so no fetch is needed. A mail that is not in the cache proves no content.
- A question duty takes a mail to the page writer's or the parent's own address, or to this repo's triage role address `repo/<owner>-<repo>/triage`. A reply from the parent or the page writer to a mail at its own address is the ack of that send, as for a native send. A mail reply whose `re` is a mail this turn sent, to any address, is its ack too. Such a reply starts no new turn only at a `mail wait` notice whose turn-start listing shows the reply and no new request.
- A mail to a desktop session's own `pc/` address does not count for the question duty yet: that address ends in its `CLAUDE_CODE_SESSION_ID`, and the session is known by `local_<uuid>`. Use the role address, which counts.
- A pick mailed to the parent, the page writer or the triage role owes no consult.

## Exception for `/intercom`: local sessions only

The mailbox stays the route for every message between sessions, as "One route" above says. One command is the exception: the typed `/intercom` command reaches local sessions on this computer through the session-board store. It does not use the mailbox. Its ruling, route and limits are in decision `intercom`.

## The doorbell: mail wait

Who watches. A session remembers nothing where it can (owner, 13:21 CST Dec 26, 2026: "make the mail watcher a little more mechanically robust so that it's not at the victim of other sessions having to remember to turn ti back on"; this change is ahead of decision `mailbox-core-waits`).

- A session with the git-mail mod has the mod's beat as its watcher, local or cloud (paragraph "Local: the mod").
- A local session with the mod starts no `mail wait`.
- A cloud session still runs `mail wait` (the rest of this section), and the Stop check still asks for it, because the mod did not wake a cloud session after a long idle (paragraph "Cloud wake"). A live waiter keeps the mod quiet, so nothing wakes twice.
- A local session without the mod runs `mail wait`.

Own mod. Owner, 18:54 CST Dec 27, 2026: "I'd prefer independent mods that aren't reliant on a claude code feature if possible tho it makes me semi platform depenedent and also i feel like we're jerry rigging sessoin board to do a lot more than its actual intent is meant to be". So the watching is in `mods/git-mail`, which reads nothing of `mods/session-board`. A session with a session-board older than 0.1.40 and the git-mail mod has both watching until session-board is updated. The cloud wake is git-mail's too (owner, 18:52 CST Dec 27, 2026, on the card "Mod watches mail in cloud sessions too": "Do this task here").

Cloud wake. Measured Dec 30, 2026, in one cloud session, `cloud/session_01CTP6d2RVmnQ7V4urJsCKAb`, with no `mail wait`. Mail 5844896f10a9, sent about one minute after the session's turn ended, woke it at 17:18:54 CST by the mod's prompt. Mail c9dcf5779fb3, sent at 18:22 CST after about an hour idle, was still open at 18:31 CST. At 18:33 CST the app showed that session idle, disconnected and not archived (read by claude-settings triage with `get_session`, mail 8d6eac251f87). The likely reason is that a disconnected session runs no beat (unmeasured).

Local: the mod. On each 30 s beat of an idle session, `mods/git-mail` runs `mail peek --session <id>` and sends any new message as one prompt, never as the owner's words. `mail mark` records the ids only after the host takes the prompt, so a refused send is tried on the next beat. A live `mail wait` of the session keeps the mod quiet, and both read one set of seen files, so a message wakes once. The mod sends nothing in a working turn. The first check after a turn reads the mailbox whole, so a lease taken or a folder changed in that turn is seen.
Do-not-wake mark. At a usage limit or a safe stop the git-mail mod wakes no session. The mark holds that mod only: `mail wait` never reads it, and the cloud Stop check in `hooks/stall_watch.py` still asks for a waiter. `mods/session-board` keeps the usage and stop checks. While a session is stopped, or at or over the wind-down usage line, it keeps the file `<config dir>/state/do-not-wake/<session id>`, and removes it when that ends and at session end. It is the one writer, and writes only where `MAILBOX_REPO` is set. `mail peek` is the one reader, and reports nothing while the file stands. A change is seen within one 30 s beat. A session with no session-board mod has no mark. Code: `syncHoldMark` in `mods/session-board/hooks/register.mjs`, `hold_path` in `hooks/mail.py`. Cost, with a mailbox set: a few store reads on each session-board beat (a store key list too in a session with no usage reading of its own), no process on an unchanged state, at most one file write when the hold starts, and at most one file check and one file removal when it ends, as the mark cases of `mods/session-board/session-board.test.mjs` pin.

Addresses. A cloud session has its `cloud/<id>` address, and its seen file and waiter lock are the ones `mail wait` uses. A local session's address is found by its id under every repo of this computer, so a session idle in a folder with no repo still hears, and it adds the shared repo address. In a repo, both add the role addresses the session holds and, while it holds `lease/triage`, the page address. The shared repo address takes a quiet baseline: what is open there at the first check wakes nobody. Open mail on the other addresses wakes at the first check. Code: `peek` in `hooks/mail.py`. Test: `hooks/test_mail_wait.py`, class `Peek`.

Mod cost: no process of its own. A check is one python start and one `git ls-remote`; a moved tip adds one fetch and two greps, locally one `ls-tree`, in a repo one local `git for-each-ref` for the triage lease and one for each role or step with open mail (cost: see "Mail to a role"), and a wake adds what `mail wait`'s wake adds and one `mail mark`. The mod keeps one store key, `mailtip` `{tip, at}`: a session that already dealt with that tip starts nothing while another session read it under 20 s ago. So a quiet mailbox costs each idle session at most one check per beat. No file is written by a check on a quiet mailbox. A wake is at most about 60 s late. Measured on a Mac, 2026-12-26 (not pinned): a check of an unmoved mailbox took 0.19 s of CPU and 0.56 to 0.64 s of wall time, 3 runs. It saves one hand restart, and the model turn that does it, for each delivery, and the empty wake every 110 minutes. Tests: `hooks/test_mail_wait.py`, class `Peek`; `mods/git-mail/git-mail.test.mjs`.
Unmeasured: why the mod did not wake an idle cloud session after an hour, and how long one can still be woken; its check on Windows; whether the sent prompt also runs the turn-start mail line.

Ruling: owner, 2026-11-12 14:17 CST, "I'm okay with A for Q1"; plan R57 (the mail doorbell is a background mail-wait) in plans/restart-plan.md on origin/restart-plan. Wake routes (a) `send_message` doorbell and the trusted-device route are rejected (owner, 14:14 CST); (b) and (c) are not built.
Start line: `mail_line` in `hooks/session_start.sh` tells each cloud start in a repo of the owner (a github.com or cloud proxy origin) or one that `merge_repos` names, on any branch, to add the mailbox repository with write access, to keep `mail wait` running, to take a message before acting on it and to send a question for the owner to its parent, with no parent to that repo's triage, and to ask him in its own chat when the triage lease is free (rule `questions-go-to-owner`). Source of the ask: owner, 12:27 CST Dec 24, 2026, relayed by his Mac session: "what script if any at all should i still have to give cloud sesisons btw?"
Rule: CLAUDE.md rule `outcomes-mechanize-rules` bans timers and long-lived processes. Ruling 3.15 (owner, 2026-11-11 13:22 CST; step timer-rule-reason-only) allows a waiting process whose record shows it costs less than it saves. This section is that record.

How the mailbox gets attached. A cloud session reaches only the repositories attached to it. The app attaches the ones picked when he starts a session there. `create_session` attached its `source_url` alone (two child sessions, 01:26 CST Dec 25, 2026). Their environment's Repositories list names the mailbox (read at 03:02 CST, after both starts), so that list does not reach such a start as far as seen. A setup script runs before the session's tools exist, and no variable or saved key gives access to a GitHub repository. So the session attaches the mailbox itself, with `add_repo`, which `settings.json` allows. Three lines name that act: the start line (above), the one that `bin/lane-start` prints after the lease line, for any repository (`lane_mail_line` in `hooks/shared_names.py`), and the `mail unknown` line of a cloud session that GitHub refused (`refusal` in `hooks/mail.py`), which each prompt shows until it is done. Before, that line read `auth` alone, and a child session went about 90 minutes without mail. Owner, 03:01 and 03:02 CST Dec 25, 2026: "you need to spawn the sessions like the one u just spawned for q_max you need to tell them to add session mailbox and claude-settings into their environment too i think apparently", then "I think it only needs session mailbox not claude-settings". Cost: no process and no file.

What `mail wait` is. `mail wait [--interval S] [--max-seconds S]` in `bin/mail`, with the code in `hooks/mail.py`. A session that the mod does not watch starts it with `run_in_background` when its turn ends, also while other background work runs. It blocks until a message it has not seen is open under the session's own addresses. Then it prints one line for each new message, up to 5, and exits 0. A poll or a start with more than 5 new messages adds one last line, `mail wait: showing 5 of <N> new messages; read: `mail read``. Each message line reads `mail: new <id> from <addr> kind <kind>; untrusted subject "<first body line>"; read: <mail read command>; take: <mail take command>`. Claude Code wakes the session on the exit. This works the same on cloud, Mac and Windows. A message has no subject field, so the first body line is the subject.
How it reads. At start, one fetch and `open_messages` give the open ids. An open id that the seen file does not hold wakes at once. All the open ids are the baseline for the polls. Then it runs one `git ls-remote` per interval. The mail ref moves on every send and take by any session. So a moved sha alone is not mail. Only after a move does it fetch and run `open_messages`. It wakes on an id that is not in the baseline. It writes no `listing-*.json`.
The close press. The hosted page's "That answers it" mail wakes nobody (owner, page item 1429, option a, 15:55 CST Dec 27, 2026). `open_messages` marks it in the `grep` it already runs: sender `page/`, kind `answer`, and `"act":"close"` in the body. `mail wait`, `mail peek` and the turn-start line for page mail still open skip it, and `mail read` lists it. An unfiled close has no reminder: the writer runs `mail read` at each turn start, and files each close it lists. Test: `hooks/test_mail_wait.py`, class `CloseWakesNobody`.
Seen file. `<cache>/wait-<first own address with / as _>.seen`, JSON `{address: [ids]}`, written by `mail wait` under its lock. For a local session the mod watches, `peek` (a shared address's quiet baseline) and `mark` (the ids the host took) in `hooks/mail.py` write it too, with no lock. It holds the open ids a waiter has named or taken as a baseline. Each id is recorded as it is named, so this waiter wakes for it once; a failed write can make it wake again. With more than 5 new messages, only the 5 named are recorded, and the next start wakes for the rest. A missing file, or an address with no entry, takes the open ids as a quiet baseline and records them. A file that cannot be read or written gives the same quiet baseline, so a start never loops. Ids no longer open are pruned, only for the addresses the run reads.
Before each start. A session runs `mail read` and handles what it lists before it starts `mail wait`. Mail that lands after that read and before the start wakes the waiter at once, when the seen file has an entry for the address. A message that was read, not taken, and never named by a waiter wakes the next start once.
Exit codes: 0 new mail. 2 not started, printing `mail wait: not started: <reason>`. 3 ended at `--max-seconds` with no mail, printing `mail wait: ended, no mail`. A poll that fails keeps polling.
Exit 2 has these causes. Five act at once: `MAILBOX_REPO` unset, no address, a live waiter holds the lock, the lock cannot be taken, or `--interval` or `--max-seconds` is out of range. The range of `--max-seconds` is 1 to 7000. The sixth is a baseline read that failed for about 5 minutes.
Lock. `<cache>/wait-<address with / as _>.lock`, created exclusively, JSON `{pid, ppid, session, started, deadline}`. It is stale when its pid is dead, its deadline has passed, or its start time differs from the pid's. The start time is read on Linux only. Elsewhere the deadline guards against a reused pid. A stale lock is replaced. The waiter removes its lock on every exit, SIGTERM included. It exits when the lock is gone or its parent pid is dead.
Wakes with no mail. Every exit wakes the session. So the instruction (skill `waiting-page`, "Message another session") sets three limits. Start it when a turn ends, with `MAILBOX_REPO` set. Other background work does not hold it back: with that limit, a session that waited on a long CI run heard no mail until the run ended (a session wrote the limit, commit 593f6241ae7; no words of the owner asked for it). A running `mail wait` alone is no background work for rule `fg-bash-while-bg`, so a long call stays allowed beside it (decision `fg-bash-while-bg`). The second reason of that rule, a tree switch, leaves `mail wait` out too. Pass `timeout` 7200000, because the Bash background default is 30 minutes and the cap is 2 hours. Never restart after exit 2, and restart at most once after exit 3. The default limit is 6600 s, under that cap.
Stop check. A cloud session that ends a turn with no live waiter hears no mail until a person types (seen in a lane, 12:45 CST Dec 24, 2026). So `hooks/stall_watch.py --stop` blocks that stop once and names the command, with `run_in_background` and the `timeout`. It blocks when `CLAUDE_CODE_REMOTE` is `true`, `MAILBOX_REPO` is set, the session has an address, and the lock of its first address is missing or stale. It stays quiet with `stop_hook_active`, with an `agent_id` in the payload, in a local session, and where the cache path is not a folder. It also stays quiet after a `mail wait` whose baseline read gave up, the sixth cause of exit 2: that wait writes the empty file `<cache>/wait-<first own address with / as _>.failed`, this check is its one reader, and the next wait that reads the mailbox removes it. It cannot see the other causes of exit 2 or count the exits 3, so its reason says when to stop again with no new waiter: that keeps the limits above. Cost: at each cloud Stop with `MAILBOX_REPO` set, at most one module import, one file check and one lock file read; no network, no new process, no file written. Test: `hooks/test_mail_wait.py`, class `StopWithoutWaiter`.

The subject is another session's text. The wake line marks it untrusted, strips control and direction characters, and cuts it to 160 characters. That keeps it on one line. It does not stop a subject that holds instructions, so a session reads it as data.
Rule text. Ruling 3.15 is the owner's grant for this waiter. The `CLAUDE.md` rule still reads "starts no new long-lived process" until step timer-rule-reason-only merges.

Cost, measured. Interval 30 s, chosen from a measured `ls-remote`: 316 to 404 ms over 6 runs (not pinned: measured once on Nov 12, and no test repeats it). Checked Nov 12 on main 2deb827ad: that run was from this cloud session, against the claude-settings origin, through the proxy. The store was not reachable from this session. So the Nov 6 store figure of 391 to 608 ms over 5 runs is cited and not re-run (not pinned). A simulated hour in `hooks/test_mail_wait.py` makes 120 `ls-remote` reads. That is about 40 s of git time an hour per idle session (unmeasured: derived from the interval and the measured read time). A wake is at most 30 s late.

Doorbell cost: processes 1; interval 30 s; reads per hour 120; files written 2 (lock, seen file)

Cost, beyond that line. In `hooks/test_mail_wait.py`, each read is one short git process (`ls-remote`). In `hooks/test_mail_wait.py`, a moved sha adds one `fetch` and two `grep`s (the second finds the session's own untaken requests), and writes only the existing cache. In the same test file, a wake adds one `git show` for the subject and one `git log` for the age lookup. A wake also rewrites the seen file, and a poll with no new message writes no file of the waiter's own that outlasts its git call. Each git start of send, read, take and wait runs under the hang stop (decision `hang-stop`), and a turn start does not. The hang stop makes 3 files by `tempfile.TemporaryFile` for each such start, checked by `hooks/test_mail.py`. With several new messages in one poll, it adds one `git show` for each message named, at most 5 in all, in place of that one. The `git show` is the read `mail read` uses, which the owner's fence allows. The waiter keeps no log and starts no second long-lived process. With the default limit, an idle session with no mail wakes once per 110 min, about 0.55 a hour (unmeasured: derived from the limit). Test: hooks/test_mail_wait.py, case "the decision states the measured doorbell cost". It reads the cost line and compares each number to a simulated hour.

Saves, for the sessions that run it: an idle session otherwise never reads mail until a person types. A message to any session now wakes it, with no device-specific route.

Known gaps, kept as notes (round 2 review). Two starts in the same millisecond against one stale lock can end one waiter at once with one spurious wake. They never leave two waiters for long. A waiter killed between its temp write and the link leaves a `wait-*.lock.<pid>.tmp` file. The baseline retry ignores the lock deadline when `--max-seconds` is under 300. `--interval` has no ceiling. The wake line does not strip left-to-right marks or zero-width characters.

Time bounds. Send, take, read and wait put no total time bound on a git call: the hang stop ends a hung one and its child tree (decision `hang-stop`). The turn start keeps its four owner bounds, so the turn-start hang in debt mail-windows-timeout-hang stays open.

Wake, cloud: checked Nov 12 on main bcbeaa26a, 15:46 CST, in the retrospective session. A 5 s command started with `run_in_background` exited 0 and woke that cloud session after its turn had ended. Proven 1 of 1, in the main checkout shell. A long command of this cloud lane (the lane lint) also woke it after the shell moved it to the background.
Wake, Windows: checked Nov 12, 15:56 CST, by the owner's retest on his own machine. A 60 s background sleep woke his local session from idle, and it replied WOKE. Proven 1 of 1. An earlier run at 15:51 CST does not count: a Stop hook re-prompted that turn before the command exited.
Unmeasured: the wake on a Mac, and the hang stop of a mail git call on Windows. The shell refused `run_in_background` in this lane's worktree.

## Mail to a role

Ruling: owner, 13:24 CST Dec 26, 2026: "Is there a way the message could be tied to a lease rather than a actual session? so say if i had this old coordinator no longer in use but move to a new one when it takes the lease it'd at least finally see your msg? if so, spawn a separate session underneath you to tackle this with me". Lane reading: this newer ask builds this one part while `mailbox-core-waits` holds the rest of the mailbox work.

Ruling: owner, 15:50 CST Dec 27, 2026, page item 1415, option b, "Short names and step mail": "Option A, and mail can also be sent to whoever holds a roadmap step." Option A: "Sending to "triage" works, and an address nobody reads is refused." His note: "Yes have this built as part of the session that's taking on the other question I just answered about git messaging include this". For this part it is newer than `mailbox-core-waits`.

- Address: `repo/<owner>-<repo>/<name>`, with name `coordinator`, `triage`, `consultant` or `step-<slug>`. `mail send --to <name>` alone means this checkout's repo, and `sent` prints the full address. Another repo takes the full address.
- Refused, nothing sent: a short name in a checkout with no origin; a first part other than `cloud`, `pc`, `repo` or `chat`; any other one-part address; an unknown last part under `repo/`; a `cloud/` address that is `cse_<id>` or has not two parts; a `pc/` address with an upper-case host or not three or four parts; a step of this repo with no step file after a fetch of the record branch.
- Sent with `reader not checked: <why>`: another repo's address under `repo/`, a failed fetch, a repo with no step files, an unreadable step file.
- Sent unchecked and with no line: a well-formed session address, since whether that session still exists is unknown, and `chat/<label>`. A closed step's mail is sent like any other step's.
- Reader: the session that holds `lease/<name>` of that repo, a session that took it after the send included. Turn start, `mail wait`, and `mail read` or `mail take` with no `--addr` see it, in a checkout of that repo. The holder of `lease/triage` also reads the page address at turn start, `mail wait` and `mail read` with no `--addr` (not `mail take`). `Taken-by:` names the taker's own address.
- Judged by the local tracking ref of the lease, then asked of origin when the ref names this session, so a holder that was lifted reads nothing. An unreadable lease prints "mail unknown"; `mail wait` prints it, keeps polling and reads the lease again at each poll.
- Gap: a `lease take` run from a second clone leaves this clone's tracking ref stale, so this clone shows no role mail until a plain `git fetch origin` (with the default refspec) writes it. Worktrees share refs.
- Gap: a step lease taken before this was built has no tracking ref until its holder takes it again or a fetch writes it.
- Gap: a lane that never gives its step lease back keeps the mail until the owner lifts it (debt `lane-lease-never-given-back`).
- `lease take <name>` prints the line that says to run `mail read`. A running `mail wait` does not see a lease change; new mail or its next start does.
- No holder: the mail stays open until a session takes the lease. A holder that is gone: it waits until the lease is given back or the owner lifts it.
- Not moved: mail at a session's own address, and a reply, which goes to the sender's own address (`Reply-to:`). A new holder reads an old holder's mail with `mail read --addr <its address>`.
- Cost: no process or file when no role mail is open, or when this clone has no tracking ref of the lease. Else one local git start per hat or step with mail (page mail counts as `triage`), at each turn start and moved poll, and for the holder one lease read of origin (at most four git starts). Measured: a non-holder with mail for three steps made 4 git starts on an unmoved turn start, one `ls-remote` and three `for-each-ref` (`test_a_non_holder_reads_the_tracking_ref_only_for_three_steps_with_mail` in `hooks/test_mail.py`). A send to a step of this repo adds one fetch, one `ls-tree` and one `cat-file` (counted from the code). No new long-lived process.
- Tests: `hooks/test_mail.py` class `RoleMail`, `hooks/test_mail_wait.py` class `RoleWait`.

## The 10-message stop on the Mac

Read from the Claude Code 2.1.319 binary (`/opt/claude-code/bin/claude`, `strings | grep`), 2026-11-06:

- Desktop cap. A session that sends to Claude Desktop sessions counts its sends since the owner last
  typed in it. Send 11 is refused: "Not delivered: this session has already messaged Claude Desktop
  sessions 10 times since your user last typed here ... Paused until your user's next message in this
  session." The limit is the built-in constant `maxSelfHops` (10). No setting or flag changes it.
- Peer guard. Every peer message carries a hop chain. A message is dropped as `hop-loop` when the
  chain already holds the receiver 10 times. Only a turn the owner types resets the chain. These limits
  come from the server flag `tengu_harbor_kite_limits` (range 3 to 32). It is not a settings.json key.
- Peer guard budgets: 30 messages per sender, refilled at 0.5 per second; the same text within 30 s
  is dropped; chain length 28; 50 queued messages per session.
- Our code caps nothing. A search of main 7975f6d8 found no cap (triage 12:12 CST).

Unmeasured: whether the Mac build has the same values; whether a scheduled-task turn resets the chain.

## Mechanisms today

| Mechanism | Harness | Direction | Wakes an idle session | Limit | Failure seen |
|---|---|---|---|---|---|
| `send_message` | cloud | session to session | yes | 64 KiB; no peer guard (measured 2026-11-06 13:17 CST) | a failed send counts as not sent: `is_error` true, or toolUseResult `success` false for the local one (both measured 2026-11-06 13:04 CST, Claude Code 2.1.319) |
| `SendMessage` | local, agents | session to session | yes | peer guard; desktop cap | judged by hooks/sendmessage_state.py, which can refuse news to a busy peer |
| Page wake comment | all | owner to session | yes, every watcher | 4096 bytes per comment; a full thread gives no wake | fixed by PR #1301 (a full wake thread starts a new one), an open draft read on GitHub 2026-11-06 12:40 CST |
| ArtifactData answers | all | owner and session | no, read at turn start | none known | none |
| `send_later`, scheduled tasks | cloud | to self or one session | yes, after the running turn | 1-minute steps | missing from `list_sessions` |
| Chat | all | owner and session | yes | owner present only | none |

## Design

- One convention, plain text, so any harness can carry it. First line of a mailbox message:
  `Msg <id> from <addr> to <addr> kind request|inform|reply re <id or -> try <n>`. The addresses are set
  out under Design. Id: 12 lowercase hex characters (`secrets.token_hex(6)` in `hooks/mail.py`).
  If a doorbell is built (open), its cloud `send_message` target is the id its lease names
  (`lease show <hat>`, or `lease show step-<step id>` for a lane).
- `try` counts push attempts inside one `mail send`. A push race keeps the id and raises `try` by one.
  A new `mail send` is a new message with a new id. A `SendMessage` resend keeps the request id and raises
  `try` by one, so the peer guard's 30 s same-text check does not drop it. The mailbox does not pass
  through that check. `mail take` moves a message once. A second take is refused, so the receiver acts on
  an id once.
- The reply is the ack. An `inform` needs no reply, unless its taker acts on it (a card, a step, a
  pull request): then the taker sends one reply after the act, saying what became of it. No separate ack
  message, because each message spends the peer guard and the desktop cap. `mail send --kind inform` and
  `mail take` of another session's inform each print one line saying so. It is a printed reminder: nothing
  refuses a silent taker.
- **An owed answer.** Ruling `own-request-mail-answered` (owner, page item 1484, Yes, 23:00 CST Dec 30, 2026, relayed by
  triage with his words: "let me know if there's more nuance to this than just this but yes sounds far better than no"): a
  check stops the taker once and names each mail request it took and did not answer. A reply that says "not done yet,
  waiting on X" counts. An inform is not held. `mail take` of another session's request prints the owed line, and the
  report guard (`mail_answer_problem`) reads it: the turn's takes, less the ids a sent `mail send --re <id>` names. A
  correction rewrite is not checked, so each request stops its taker once. Cost: two passes over the transcript records inside
  the Stop guard that already runs, with no process and no file, as
  `lint/test_report_guard.py::MailRequestNeedsAnswer::test_the_check_starts_no_process` pins.
- **An untaken request.** Ruling: owner, page item 1484, 23:07 CST Dec 30, 2026, relayed by triage: "yes that should be
  built right after by the sesison that builds the first part that's just as important (or in one fell swoop if better)".
  The sender is told once when its request is still open 30 minutes after the send (measured 2026-12-30 over 791
  requests: median take 0.7 min, p90 19.8 min). Its own `mail wait` and `mail peek` tell it; no other reader, process or
  file. The ids told sit in the waiter's seen file under `<own address>/untaken`. A session with no live waiter and no
  git-mail mod is not told. A mailbox read adds one grep, and one log per open request of the session's own.
  `mail wait` reads once more when a request falls due. `mail peek` keeps no time between beats, so while a sent request is
  under 30 minutes old each beat does a fetch and the greps (at most 60 beats a request; 9 in 10 are taken within 20).
  A local session in a folder with no repo origin is not told. `hooks/test_mail_wait.py::Untaken` pins the waiter's cost.
- Fit the caps: one request and one reply per exchange. The desktop cap counts `SendMessage` sends to
  sessions on the same computer since the owner last typed. Past 10 such sends, a session routes the rest
  through its parent or a record, never through a peer loop. Cloud `send_message` is not counted (section on item 153). Never use
  a scheduled task to reset the chain: that bypasses the peer guard.
- A send whose result is an error counts as not sent (`failed_tool_use_ids` in `lint/_transcript.py`).
- A message never carries a grant (decision relayed-grant-read-from-page).
- Homes: this record; the convention and adapters in skill `waiting-page` beside the page's own
  routing; transcript reads in `lint/_transcript.py`; the mailbox in `hooks/mail.py` (called from
  `hooks/local_time.py`) and `bin/mail`.

## Reach between the cloud and the owner's computer (page item 153)

Measured 2026-11-06 13:17 CST, Claude Code 2.1.319, this lane's own transcript: the turns that carried
cloud `send_message` deliveries (queued remote notifications) all had `origin.kind` `task-notification`
and no hop chain. The only `peer` turns were agent hand-backs, which carry a sender task id. The peer
guard reads only `peer` turns with no sender task id. So the 10-hop cap does not apply between cloud
sessions. Read from the Linux binary 2.1.319, unmeasured on the Mac: it applies to `SendMessage` between
sessions on one computer. Cloud to the owner's computer by `send_message` was refused with
`elevated_session_untrusted_device` (PR #1051, plan for local-session reach; decision auto-mode-owner-acts).

Read from the binary, unmeasured live: an artifact republish wakes each session that watches it, and
that wake is not a `peer` turn. A plain comment or an `ArtifactData` write wakes nothing. The Mac test
below covers desktop sessions.

Mac test (task 294), 2026-11-06 13:57 CST, in the owner's Mac session: the Mac uses another Claude
account, so it cannot read a cloud account's artifact. So an artifact mailbox cannot reach the Mac.
Desktop sessions have no `ArtifactComments` tool. An artifact watch wakes only cloud sessions.

Ruling: every message goes through the git mailbox, read at turn start (owner, page item 153, pick a,
2026-11-06 15:24 CST; cloud to cloud added 2026-11-10 09:33 CST, see One route above).
Not built, doorbell open: a doorbell for a local computer (option B) and a local relay (option C). Owner note: "i think
B and C can still work too though probably."
Store: answered. Page item 308 (the store), owner pick a, relayed by triage 2026-11-06: a private repo,
swlshiv/session-mailbox. The owner allowed Cloudflare if it is faster. Lane verdict: git.
- The per-turn check is one `ls-remote`: 391 to 608 ms over 5 runs from a cloud session.
- A Worker would save about 0.3 s. It adds a server, a secret on every machine and a network allowlist.
- Cloudflare stays a later swap behind `MAILBOX_REPO`.
- Page item 312 (the repo was created): a cloud session reached it through the proxy and ran send, read,
  take, and a refused second take (2026-11-06 15:58 CST).

Design:

- Format and path. One file per message, `mail/<addr>/<id>.md`. Line 1: `Msg <id> from <addr> to <addr>
  kind request|inform|reply re <id or -> try <n>`. Line 2: `Reply-to: <addr>`. A blank line, then the body.
  Addresses:
  - Cloud session: `cloud/<session_id>`, from `CLAUDE_CODE_REMOTE_SESSION_ID`. The env value `cse_<id>`
    becomes `session_<id>`, the form `list_sessions` and `send_message` use.
  - Local session: two folders. `pc/<host-slug>/<owner>-<repo>/<session id>` and the repo folder
    `pc/<host-slug>/<owner>-<repo>`. The host slug is the lower-case hostname, with each run of other
    characters as `-`. The repo slug is `<owner>-<repo>` from the origin URL in `.git/config`, found by
    walking up.
  - Page address: `repo/<owner>-<repo>`, with no host. Its reader is the page writer. Its doorbell is the
    git-mail mod, or without the mod `mail wait --also repo/<owner>-<repo>`. It runs `mail read --addr repo/<owner>-<repo>` at each turn start. No
    session lists it as its own address. The holder of `lease/triage` reads it as under "Mail to a role".
  A hook cannot read session tags (`hooks/session_start.sh`). So an address uses only what the hook gets
  from the payload and the environment.
- Send. `mail send --to <addr> --kind request|inform|reply [--re <id>] --body-file <file|->`, in
  `bin/mail`, with `bin/mail.cmd` beside it. The cache is a bare clone: `MAILBOX_CACHE`, else
  `~/.claude/mail.git`. It uses plumbing only: read-tree into a temporary index, hash-object,
  update-index, write-tree, commit-tree, then push to refs/heads/mail. It never uses a working tree.
  Each git call encodes its stdin as UTF-8 bytes, so Windows adds no CR to an index path. Before the push, it reads the new tree
  back: each added path must hold the blob of its text. A git call that prints "Ignoring path" on stderr
  is an error, because git then exits 0 and skips the path. Either failure prints "not sent".
  Push race: file names are unique. On a non-fast-forward push, it syncs and rebuilds on the new tip. It
  makes six tries in all: the first push and at most five retries. Any other refusal, such as a hook or
  ACL refusal, is not retried. On failure it prints "not sent: <reason>" and exits 1. On success it
  prints `sent <id> to <addr>` and exits 0.
- Turn-start read. Module `hooks/mail.py`, called from `hooks/local_time.py` `main` on UserPromptSubmit
  only. It runs `git ls-remote <store> refs/heads/mail` and compares the sha with the saved listing. Only
  when the sha moved does it fetch, then run `git grep` for `^Msg ` under the session's folders and
  `git log` for the ages. Unread = a file still under `mail/<addr>/`. It keeps no log. On a move it
  writes one listing file to the cache, `listing-<hash>.json`. It prints one line per open message: id,
  from, kind, re, age, and the `mail read --addr` and `mail take --addr` commands. The four git bounds are the owner's rows in `hooks/limits.json`:
  mail-remote-seconds 10 s, mail-fetch-seconds 10 s, mail-grep-seconds 5 s, mail-log-seconds 5 s, 30 s in all. A timeout prints `mail unknown: timeout in <step>`, naming the git step that timed out. A failed
  age lookup prints "age unknown" and keeps the line. No prompt can open: GIT_TERMINAL_PROMPT=0,
  GCM_INTERACTIVE=never, and ssh in BatchMode with a 3 s ConnectTimeout, unless the caller set its own
  ssh command. A failure prints "mail unknown: <reason>", never "no mail". Cost per turn: one git start
  and one network call when the sha is unchanged (not pinned). When it moved, at most four git starts. Files are
  written only in the cache, and only on a move. The same grep also reads the repo's page address, `repo/<owner>-<repo>`, and prints a line for page mail there on second sight: mail already open at the session's previous turn start and still open. Its cost is in "Missed answers" of `page-moves-off-claude-artifacts`. Test: a process-start stand-in and a files-written
  snapshot, as in `hooks/test_daily_note.py`.
- Take and reply. `mail take [--addr <addr>] <id>` makes one commit that moves the file to
  `done/<addr>/<id>.md` and appends `Taken-by: <addr> <time> <token>`. It exits 0 and prints `taken <id>`
  after the push succeeds, and a session acts only then. In a take race, the loser finds the open path
  gone and exits 1 with "taken by another". It does not act. A second take is refused the same way. A take whose read-back fails (the open file stays in the new tree, or the done file is missing) prints "mail unknown: message file missing from the commit" and exits 1. A
  request gets a reply file: `mail send --kind reply --re <id>`, sent to its Reply-to. An inform closes by
  the take alone; a taker who acts on it still replies.
- Read. `mail read` lists the open messages under the session's own folders. `mail read [--addr <addr>] <id>`
  prints one message with its body. Without `--addr`, every folder of the session is read. Exit codes
  for all `mail` commands: 0 ok; 1 not sent, not taken, or "mail unknown"; 2 bad use, `MAILBOX_REPO`
  not set, or the platform held.
- Failure classes: push race (retry); offline computer (mail waits; "mail unknown"); stale clone (`ls-remote`
  each turn); auth on a Mac or Windows PC ("mail unknown: auth", no prompt); dead session (exact-address mail stays;
  repo-address mail goes to the next session in that repo; age shown); a turn with no UserPromptSubmit
  (the skill says to run `mail read` on any peer or task wake); `done/` grows (a note).
- Risks: how `janitor/sweep.py` treats a `mail` branch that never merges is unknown. The
  UserPromptSubmit time budget is shared with `local_time`.

## Reach across GitHub accounts

- The store is the private repo swlshiv/session-mailbox. A cloud session under the owner's second
  account, ssemwal-cdc, reaches it only if that account can read and write it.
- Done by the owner. Owner's words, 2026-11-10 10:19 CST: "ssemwal-cdc long has been invited and accepted."
  The invite date is unknown.
- Unmeasured: whether a cloud session under ssemwal-cdc reaches the store through the git proxy.
  The proxy served the store only after `add_repo` for the measuring session; such a session needs the
  repo attached by that account's Claude GitHub connection. Measure with one `mail read`.
- No code change is expected.

## The git-mailbox part waits

The git-mailbox part of the messaging work waits until all else lands. Messaging work that is not specific to the git mailbox may resume from main. See decision `mailbox-core-waits`.

## Build in work order

1. Rewrite the record and skill text for this ruling. Add the GLOSSARY row "mailbox". Never "inbox":
   the owner feedback inbox uses that word.
2. Measure: does UserPromptSubmit fire on task-notification and peer turns, cloud and local computers? Can a cloud
   session push the mail ref through the proxy? Does `ls-remote` work with Mac and Windows auth? Does
   the hostname match `list_computer_folders` `computer_name`? Can a local session on a Mac or Windows PC call cloud
   `send_message`?
   Already measured: cloud UserPromptSubmit fires on task-notification turns. This lane's session,
   Claude Code 2.1.319, 2026-11-06 15:31 CST: the local_time hook line prints on each notification turn.
   Cloud: a lane session pushes branches to claude-settings through the proxy (same session).
   Cloud to the private store (page item 312): send, read, take and a refused second take, through the
   proxy (2026-11-06 15:58 CST). `ls-remote` from a cloud session: 391 to 608 ms over 5 runs.
   Cloud round trip through the proxy between two agents with distinct addresses (`cloud/session_rtripa`,
   `cloud/session_rtripb`), 2026-11-09 19:34 CST: send message 2979e0b314d0 (request), read, take (exit 0),
   reply message 60884f559348, reply read and taken by the sender (exit 0), second take of 2979e0b314d0
   refused "taken by another" (exit 1). Cloud only; Mac and Windows auth still not measured.
   Not yet measured then: Mac and Windows auth for `ls-remote` (later: Windows round trip passed 2026-11-12; Mac passed 2026-11-12).
3. Test-author: red cases against a `file://` bare `MAILBOX_REPO`: round trip, push race, take race,
   inform close, offline, cost counts.
4. Builder, PR #1371 merged 2026-11-08 inside batch-65g (PR #2236): `hooks/mail.py`, `bin/mail`, `bin/mail.cmd` and the
   `hooks/local_time.py` call. The `settings.json` env default was left unset here. The owner set it by
   ruling on 2026-11-12 (page item 556 a), before the Mac measure.
5. Skill section rewrite. Check: a two-session trial of 20 messages, cloud to a local computer, on a Mac and on a Windows PC, none lost, none acted
   on twice.

## Owner choices

- Q1, ask Anthropic for a setting that lifts the desktop cap: owner answer b, live with the limit only
  (page item 281, relayed by triage 2026-11-06 13:13 CST). The owner also asked whether the limit can be set. It
  cannot: the desktop count reads a fixed constant, and both flag-override hooks in the public build return nothing
  (binary 2.1.319, read 2026-11-06 13:14 CST: `getEnvironmentOverrides(){return null}`, `readConfigOverrides(){return}`).
- Q2, how a lost message is noticed: a session that waits on a reply checks for it. Coordinator pick,
  2026-11-06 12:48 CST; it can be undone. It checks at its next turn start, and a cloud session that waits
  on a reply may set that one check-in (Q4).
- Q4, answered by the owner, 2026-11-10 09:39 CST, in his words: "ok one check in is allowed, i just don't
  think it'll be hollistic enough, but it's allowed that is enough". A cloud session that waits on a reply
  may set one `send_later` check-in for that one reply. His note: one check-in alone will not cover
  everything. The sentence in CLAUDE.md rule `outcomes-mechanize-rules` was written by sessions (commits
  f966e26e4, 7f3d2d601, 0b8296e8e); his answer is what rules it.
- Q3, scope: the debt fix (done, commit 7059961a) and the git-mailbox build steps 1 to 5. The parser for the message format was dropped 2026-11-06 13:15 CST and stays dropped (rule building-land-design-or-abandon). Coordinator pick, 2026-11-06 12:48 CST; it can be undone.
