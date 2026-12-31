# Owner feedback goes to an inbox before the turn ends

## The ruling

A hook writes every owner message to a per-session inbox. When the owner sends a burst, the session
must jot each of its messages down as kinded items before a turn can end. No word opens or closes
capture (owner, 2026-10-26 20:57 CDT). Reason: a session acted on the first item of a burst
and lost the rest, and the old `fb` and `fb done` words were easy to forget.

Each repo has one feedback inbox that every session writes to (owner, 2026-11-01 17:44 CST).
Feedback given in any session reaches the repo it is about, not only the session's own inbox.
The repo's inbox is its triage session (project-ops operating model, Filing). There is no new
store: cloud sessions share no `~/.claude`, so a file under it would not reach them.

Triage's outbox is a separate store: `roadmap/outbox/` on the record branch (skill `project-ops`). Whether it stays the place for rulings is open. See decision `outbox-ruling-home-check`.

- **Capture.** The UserPromptSubmit hook appends each owner message verbatim, less any app block ahead of
  the typed words, with its Central time,
  to `~/.claude/handoffs/<session_id>.inbox.md`. The file is outside git. A note typed on a
  waiting-page card is captured the same way. A PostToolUse
  hook on `ArtifactData` (`local_time.py --page-note`) acts on a `get` of `answers` only: the routing
  session's re-read of `answers/<id>`, so an undone or withdrawn answer is never saved.
  Each answer is appended as one block when its `data.note` is non-empty, not `accepted pick`,
  and not a parked-line act (`parked: true`, whose note is the entry's own text).
  The block is stamped with the answer's `at` in Central, with the one-line text `Waiting page note, item <n> (<item>): <note>`.
  The label leaves out a missing n or item.
  The label adds no line. So the Burst bullet's test judges a saved note as it judges any other message. The file `<session_id>.inbox.pagenotes` holds
  one key `<url>|<doc_id>|<at>` per saved note, and a repeat read saves nothing. Cost: one process
  start per `ArtifactData` call (unmeasured). Files are written only when a read of `answers` returns a new note:
  the inbox and the key file. A failed save tells the session to jot the note by hand.
  A page answer that arrives as mail is saved by `bin/mail take --store-branch`, through the same function
  (`save_page_notes`): the same skips and block, in the inbox of the session that runs the take. Its key holds the
  mail's address in place of the url. A failed save, or no session id, is named on stderr.
  Cite: `bin/mail` `save_note` and `capture`; `hooks/local_time.py` `save_page_notes`; `skills/waiting-page/test_store_write.py`
  `NoteToInbox` and `NoteWithNoSessionId`.
  A prompt that is only a bash-input echo (`<bash-input>`, `<bash-stdout>` and `<bash-stderr>` records,
  the trace a `!` command leaves) is not saved: it holds no word of the owner's own (owner, pick 983 a,
  saved 19:16 CST Nov 18). The pick covers bash-input turns only. A paste-only prompt is saved. A tag
  quoted in owner words, or owner words beside a record, keep the whole prompt. A session's own
  cron-fired check-in is not saved either (see Notices).
- **Notices.** A message that starts with a tag in `shared_names.MACHINE_TAGS` is agent or system
  text. It is never captured, and it does not count toward a burst. An app block ahead of the typed
  words is the one exception: capture saves the words without the block (`override._typed`) and without
  the artifact view element after it (`_transcript.strip_view_note`). It saves nothing when none are left
  or they start with a head in `shared_names.BEHIND_BLOCK_HEADS`: a notice tag, an app frame, a reminder
  with attributes, or the brief a host writes for a started session (`Background` or `Task` head). The Stop
  check reads owner records the same way. Hand-backs and the
  `<cross-session-message` frame are skipped. That skip is a bandaid (owner ruling 2026-11-01
  04:29 CST, covering this skip only; debt `inbox-saves-other-notices`, which tracks other notices
  the inbox saves). Other peer messages are skipped by a tag, or by their own transcript record
  (next sentence).
  A prompt is also not saved when its own transcript record is a harness turn, not the owner's typed turn.
  Such a record is a session's own cron-fired check-in, a peer message, a task notice, or a record that
  `override._owner_text` refuses. `is_harness_prompt` in `hooks/local_time.py` judges it, after the tag
  skip and the bash-input echo skip. The skip needs that record to be a `user` or `assistant` record and the
  last one in the tail (condition (1) below). The own record is the last prompt record in the transcript's last MiB
  whose words equal the prompt's typed words (`override._own_record` over `override._typed(prompt)`). A
  prompt record is a turn-starting user record, or a queued owner message (a `queued_command` attachment).
  The prompt is skipped only when both hold:
  (1) the own record is the last `user` or `assistant` record in that tail (`override._tail_scan`).
  Attachment, queue-operation and hook_success records do not count as later records.
  (2) `override._owner_text` returns None for the own record: isMeta, a compaction summary, promptSource
  `system`, a turnOrigin other than absent or `human`, an origin kind other than `human`, a command record,
  or a fired task.
  A queued owner message (a `queued_command` attachment) is never skipped: condition (1) needs a `user` or
  `assistant` record, and an attachment is neither. `_owner_text` reads only the record-level `origin`, so it does not
  see an attachment's own `origin`. Unmeasured whether the harness ever sends a check-in that way.
  Unknown saves the prompt: no path, an unreadable or cut-short transcript, no matching record, or any error.
  An older identical record does not skip a prompt by itself. A conversation record after it, such as its
  reply, makes it an old record. So a typed prompt whose words equal an older check-in is saved when a
  conversation record follows that check-in, even if the prompt's own record is not yet on disk. Only one unsafe case is left. It is a typed prompt whose words equal the newest
  check-in, with no user or assistant record since, when the prompt's own record lands after the hook. A reviewer's
  approximate count (2026-12-06): 0 of 960 owner-typed records in 62 local transcripts repeat an earlier
  harness record's text.
  Tests in `hooks/test_feedback_inbox.py` pin: each harness mark alone (isMeta, promptSource `system`,
  turnOrigin `scheduled`), each with a control; a check-in followed only by attachment, queue-operation and
  hook_success records, which is skipped; a check-in followed by an assistant record, which is saved; two
  identical records in each order (typed then check-in: skipped; check-in then typed: saved; check-in then
  assistant: saved); a fired task, a compaction summary and a command record, each with a control; an unknown
  save; a non-string `transcript_path`; and a task notice or a bash-input echo, which opens no transcript.
  No case pins a peer or task-notice record, though `_owner_text` refuses both by their turnOrigin (`peer`,
  `task_notification`).
  Measured 2026-12-06 in one session's transcript of 74.5 MB. Source: a one-off script and a timing
  run, neither in the repo. A cron-fired check-in's user record: isMeta true, promptSource `system`,
  turnOrigin `scheduled`, wakeupSource `schedule_wakeup`, and a wakeupText (15 records). A peer
  message's: isMeta true, promptSource `system`, turnOrigin `peer` (38 records). A task notice's:
  turnOrigin `task_notification` (179 records). A hook feedback block's: isMeta true, rowSource `hook`
  (30 records). Without this rule, 44 of 68 saved inbox blocks of that session were its own check-in
  prompts. Each made the Stop check demand a filing item: a chore, not a false grant.
  Cost: at most one transcript tail read per prompt, in `capture`. A prompt that starts with a
  MACHINE_TAGS entry, or is a bash-input echo, reads none. An app-led prompt is judged by the words behind its
  block, so one with typed words that pass those skips reads at most once. An ordinary typed prompt opens the transcript once,
  and a tag or echo skip opens none: `case_early_skips_read_no_transcript` in `hooks/test_feedback_inbox.py` pins both.
  The read is `override._tail_scan`, which opens the file at most once and reads its last 1 MiB. It gives the prompt
  records and the offset of the last `user` or `assistant` record. `override._tail_prompts` returns the first of
  those, so it is the same read. Timing: 79 ms median (73 to 195 ms over 7 runs) on a 74.5 MB transcript,
  measured 2026-12-06 on `_tail_prompts` before `_tail_scan` existed; no test pins it. `_tail_scan` makes that
  same read and adds a `type` field check per record; its timing is unmeasured. The read is not shared with the
  grant reader, which reads only after a word gate. No new file, process or timer.
  Pre-existing, not new: on main, `override._typed` already loads guard_core, through `_transcript_module`,
  on every prompt, because `grant()` calls it in the same hook process.
  `case_local_time_loads_no_guard_module` (`hooks/test_shared_names.py`) is named for the hook loading no guard module, but its `python -c`
  probe cannot import `override` from the repo root, so the grant path, which loads guard_core, never runs.
  The new check adds a second caller of that load, not a new load.
  Measured 2026-12-06 in one session transcript, over 69 scheduled-prompt records: in 68 of 69, the records
  right after the user record are attachment (output_style) then attachment (hook_success) records, before any
  later user or assistant record. That count shows the order of records in the file, not when each was written.
  Not measured: whether the own record is on disk when the hook starts or ends. When it is not yet on disk, a
  recurring check-in with identical text matches an older check-in that has assistant records after it, so it is
  saved, and the skip does nothing there. Also unmeasured: whether the hook payload carries an origin field.
- **Burst.** A turn's messages are the ones captured since the last Stop. They are a burst when there
  are two or more, or when one message has three or more non-blank lines or two or more bullet lines.
  Only a burst's messages need items. A lone message of one or two plain lines never triggers the guard,
  except a message the owner typed while the session ran (owner, 16:17 CST Dec 12, 2026, ruling relayed
  through the handoff-audit lane). Capture sees it as a `queued_command` attachment
  that `override._owner_text` accepts, and leaves its key (`local_time.mid_key`: the stamp and a hash of its
  words) in `<session_id>.inbox.mid`. The guard adds each message whose key is there to the burst
  (`feedback_guard.burst_indexes`, argument `mid`). Cause of the old gap, read Dec 12, 2026 in one
  session's transcript: capture was never the loss. Of its 54 saved messages, 2 owner messages and 3 saved check-ins had no item. Each of 29 queued owner messages in it has an inbox block,
  and each one's UserPromptSubmit hook record follows the attachment. The loss was the burst test. A Stop
  between two messages leaves each alone in its own window, and a lone short message needs no item. Cost: no
  added read, since the record comes from the tail read the check-in skip makes. At most one line is written per mid-turn
  message. At most one read of the small file per Stop that has an inbox. No timer, no process, no new hook.
  Known limits: a record not on disk when the hook runs leaves no key, and the message is judged as before.
  A typed message that opens a turn and stands alone is still a lone message (Departs from: the owner named
  mid-turn messages only).
  The guard keeps its turn count in `<session_id>.inbox.turns`, beside the inbox. When the count is missing or damaged,
  every saved message counts as this turn's. So the guard fails toward asking.
- **Jot, not solve.** For each burst message, the session writes one or more items: an id, one kind,
  and a home. The work can wait. The jotting cannot.
- **Spare items.** An item appended later sits under a later heading. A burst message with no items
  takes one spare item from below it: an item whose id minute (`fb-HHMM-`) is the message's heading
  minute. The spare item's heading is of another minute and is not before the message. The heading's date and local clock time are
  before the message's clock minute on the next calendar day. The id holds no date, so from that minute on
  "2341" could mean either message (owner, 12:58 CST Dec 13 2026, "approved": a late line for a 23:41
  message counts until 23:41 the next day; no chosen number). A later heading of the same minute keeps all
  its items. One item covers one message. An item
  above its message never counts. The guard judges a spare item as the covered message's own item, so its
  home, send and grant checks apply. A heading that loses its only item to an earlier message then has
  none. A message outside a burst takes no spare. Cost: in memory, it copies each block's item list once
  per Stop. For each burst message with no items, it then reads the heading of each later block, and the
  item lines of those that qualify, until it takes one.
- **Kinds and homes.** `ruling` (a decision on a question): a decision record or a rule. `task`: the
  repo's todo or debt store. Each of the two names its file path first. The handoff and memory hold only
  in-flight notes, so they are never the home of a ruling or a task (owner, 2026-10-26, "re-point it").
  The homes come from `lint/layout.json` and the repo's extras file: layout keys `decisions`, `rules`,
  `claude-md`, `agents-md` for a ruling, and `todo` (a repo's extras key), `debts`, `notes` for a
  task. The frozen old notes file (`debt-notes`) is no task home: it takes deletes only. In claude-settings the `todo` file is an empty stub (Dec 6 2026: its open items are roadmap steps; the done ones landed on main; the key stays for repos that keep a todo file), so a task here names a debt or `step:<slug>`, when a branch holds roadmap/data/steps/<slug>.json; a ruling
  never does. `question` (answered in the reply): `answered`. `note` (context with no decision): `noted`, or
  `not-a-grant` when the message holds a grant word that is no grant. `standing` (a session-only process):
  the handoff's process-only section, re-read after compaction. Promote it to a ruling to keep it.
  `repo` (feedback about another repo): home `repo:<owner>/<name>`. The session sends the owner's
  message, with its items, to that repo's triage session (`lease show triage` in a
  checkout of that repo names it). The page writer writes the page: triage, while it holds `lease/triage` (owner, 2026-12-05 22:28 CST, "a: one lease", relayed by the Mac lane; gloss is the Mac lane's; decision `lease`). In a run with one lane, the lane wears
  triage's hat (owner, 2026-11-10 14:32 CST, G9, triage always writes the page; 14:33 CST, G10, roles are hats). Feedback about the
  session's own repo keeps the ruling and task homes.
  The page writer rewrites each waiting-page comment wake in claude-settings into the shared template, and never answers it in a thread (owner, 2026-11-10 09:13 CST: every page feedback goes into the shared template mechanically; ruling c164: rewrite the item, never a thread reply). The wake's inbox block needs a `task` item with home `step:<slug>` (a step whose file on the record branch names the template) or a `note` item with home `not-page-form`; the Stop guard's page-form rule (`page-form-to-template`) checks it.
  A message with a grant word (approval, approve, approved, grant, granted, authorize, authorized,
  authorised, go ahead, go-ahead, "permission to", "permissions to"; whole words, any case) and an act
  or scope word (merge, push, delete, deploy, release, publish, always, standing, "from now on", and
  all, any or every right before repo, repos, PR, PRs, branch or branches), fenced text left out, needs one of four
  homes: a `ruling` item whose home passes, an open `page` item with its send, a `note` item `-> not-a-grant`, or an
  open `note` item `-> once:<act>` for a one-shot approval (one that other sessions need also has a `roadmap/rulings/` entry, decision `questions-go-to-owner`). A closed `page` item is none of them:
  `grant_problem` in `hooks/feedback_guard.py` reads only open items. A once: home is barred when the message holds a standing
  word (the guard's STANDING list, such as "whenever", "going forward", "each time", "until withdrawn", "any open").
  A standing grant's ruling home may also be `settings.json` or `.claude/CLAUDE.md` at the repo root, if some
  branch tracks it. A plain ruling there still blocks. A lone short message counts. Risk kind: named
  incident. F47 (an all-repos grant left in chat) and F31 (a grant homed to the handoff), in the
  owner-feedback audit (claude-settings draft PR #1008, `docs/plans/owner-feedback-audit.md`). Landed
  2026-11-02. Cost: two regexes on text in memory.
- **The guard.** A Stop check refuses to end a turn in four base cases, and in the Pages, grant and
  closed-note cases below. A burst's message has no item and no spare item. An
  item has no kind or home. A ruling or task, open or closed, names a home that is not a file under its
  kind's layout paths that some branch's tree holds. An open standing item id is missing from the
  handoff. It reads ids, so a whole-file handoff rewrite that drops a standing item goes red. A message
  with no items is reported with the inbox file's path, its heading line and line number, and an
  example item, then each kind's home (`ruling -> <homes>; task -> <homes>; question -> answered; note -> noted;
  standing -> handoff; page -> page:<n>; repo -> repo:<owner>/<name>`, with the closed-note and grant homes in the note's text). Items added in any later turn count, so the session needs no new heading. A home outside
  its kind's paths is reported as not a tracked home of that kind, with the homes listed. The check blocks
  nothing on `stop_hook_active`, so it cannot loop, but it still counts that turn's messages and
  judges repeats (the Repeats bullet). When the session's
  folder is in no git repo, or the layout cannot be read, it checks no ruling or task home and says so
  in one line. Cost: the homes of one Stop (ruling, task and closed note) take, per repo, at most 3 git
  starts for a Stop whose reads all complete, however many items, plus one `git rev-parse` per distinct folder an
  absolute home names. The Stop's root reads (one per folder, up to 2) come first. A `git cat-file` reads every home on
  `refs/heads/main` and `refs/remotes/origin/main` at once (a `step:<slug>` reads origin's record branch ref,
  `ruled_store.record_refs`). Only the homes that miss there cost a `git for-each-ref` and a `git cat-file` over every
  ref, shared by all misses; its time limit grows with the misses, up to `ruling_home.SLOW_BATCH_TIMEOUT_CAP`. A process keeps
  each answer a successful read gave; a failed read keeps nothing. When a repo's read fails (a timeout or a
  missing git), the Stop remembers it: each home of that repo that needs a git answer stands the check down
  with no further git start, as main's per-item reads did. A home of the wrong form is still reported. The verdict differs from main in two cases. A failed fast read falls to the slow path,
  where main read False. A read that runs past its time limit, while main's one-path reads would each have fit (about 10 misses under load), stands that repo's missed homes down: they pass with a system message, where main would report them. The earlier cost
  grew with the item count, and the all-refs `cat-file` took about 3 s over 3,745 refs: 155 kills of the 60 s
  Stop hook in 6 hours on Dec 3, 2026. The proof is a count of starts, not a clock (`CostTests` in
  `hooks/test_feedback_inbox.py`; the absolute-home, two-root and timeout bounds are in `HomeReadTests`).
  A step path's fast read uses the record-branch ref only. Reading main too on the fast path was declined: it saves only a slow-path read (cost only, same verdict).
- **Pages.** `page` (the owner's ruling answers waiting-page item n): the home is `page:<n>`. The guard
  checks each open one, in every block that holds one, burst or not. A `[closed]` one is never checked.
  It blocks until the transcript shows a send after the owner's message. The send is a send_message or
  SendMessage naming n, a `mail send` shown `sent` whose stored mail names n (decision `session-messages`,
  "Receipt"), or an ArtifactData write (set, update or batch) whose input has `n` equal to the
  item number in collection `items` (rule `questions-go-to-owner`). The k-th block with text T anchors to
  the k-th owner record with text T. An owner record is a user record, or a queued message (an owner
  message typed while the session runs, a `queued_command` attachment). A peer's words and machine
  notices are never owner records. A missing transcript passes every block with a systemMessage. A block
  with no owner record for its text passes alone, with a systemMessage. Cost: one whole transcript read
  per Stop, only while an open page item exists (unmeasured). It writes no file and starts no process. Risk kind:
  named incident. On 2026-10-30, item 98 was answered in a coordinator's chat at 15:41 and never sent to
  the page writer, who asked again at 16:07. Landed 2026-10-30.
  A chat answer to a page item needs the same proof. An owner block whose whole text is such answers
  (`<n> <letter>`, letters a to h, as `143 b`, `143b`, `143: b` or `143 b.`; an optional parenthetical;
  answers separated by commas or lines, as in `137 a, 138 b (done)`), in a repo with a waiting page
  (layout `waiting_page`), needs a send for each n. Only an n that an open `page` item of the block names
  is left to that item. No other item line stands in for the send. Prose that holds a number is no
  answer, and `1 y, 2 n` is none. Risk kind: named incident. F46 (the answer "143 b" never reached the
  page writer) and F43 ("99 a (done)", the same shape), same audit. Landed 2026-11-02. Cost: for each
  such block, one `git rev-parse` and one transcript read, inside the Stop process (unmeasured). The transcript is
  read only for such a block in a repo with a waiting page, or for an open page item or an open answered question. No file written (a
  case proves it). Known gap: an answer
  to a page item inside a longer message, or in prose, is not caught: the guard cannot know which prose
  answers a page item.
- **Repos.** `repo` items (feedback about another repo): the home is `repo:<owner>/<name>`. The guard
  checks each open one, in every block that holds one, burst or not. A `[closed]` one is never checked.
  It blocks until the transcript shows, after the owner's message, a send_message or SendMessage whose
  text, or a `mail send` shown `sent` whose stored mail, names `<owner>/<name>` as a whole token. Letter case is ignored; a trailing period or URL path
  still counts. The home is read as a ruling home is (`home_path`). Backticks or quotes come off only when
  both ends match. A `#anchor` drops. A trailing `:,;.` strips. Then the `<owner>/<name>` check runs. A home
  part that is not letters, digits, `.`, `_` or `-` is malformed and blocks. Same anchoring and owner-record
  rules as Pages. The stand-down systemMessage starts "Feedback guard: repo sends not checked"; the page one
  starts "Feedback guard: page sends not checked". Cost: the one transcript read Pages makes, per Stop, only while an open page or repo item
  exists (unmeasured). No file written, no process started. Risk kind: likely risk (owner-named gap, 2026-11-01).
  Landed 2026-11-01. Known gap: the guard cannot tell the send went to that repo's triage, only that it
  names the repo.
  A `paused:` field holds the item with no send. It goes after the home, in this form:
  `paused: owner <YYYY-MM-DD> <HH:MM> <zone>, "<ruling words>"`. The comma after `owner` is optional. The date
  and the time may come in either order, with the zone right after the time (`owner, 11:08 CST 2026-11-25, "approved"`).
  The zone is `CST`, `CDT`, `UTC` or an offset `+HH:MM` or `-HH:MM` (hours 00 to 14, minutes 00 to 59). The date and
  time must parse. The quote needs one character that is neither blank nor a quote mark.
  Only `owner` decides: a session writes the item, so a pause by any other person would let it clear itself.
  Any other `paused:` is ignored, an empty one, a malformed one, or one placed before the `->`. The item still
  blocks, and the reason says the pause was ignored and points here for the accepted form. A valid pause does not rescue
  a malformed home. A paused item stays open. Ruling: owner, 11:08 CST 2026-11-25, Q14 E1 (A4.12), "approved"
  (decision owner-feedback-inbox). It protects: an owner who paused an item is not nagged, and a session is
  not pushed to send what he held. Out of scope: guessing a triage target, since main has no triage picker.
  Departs from: stalled-steps' paused set (owner, coordinator or triage) — a repo item's pause counts only from owner
- **Page filing.** In a repo with a waiting page, an open `page` item whose send is proved also needs its
  number filed. The guard reads the waiting copy, the `items/` folder of the waiting export on
  `origin/<record branch>`, as of the last fetch. It fetches nothing. A read-back also proves the filing:
  an ArtifactData get, list or query of the waiting page's `items` collection, or a claude-artifacts `db_get`,
  `db_list` or `db_query` of it, after the owner's message.
  Its result must return a document with `n` equal to the number. A read with `out_dir` or `as_file` does
  not count, because its result lists files. The guard blocks when neither holds the number. The remedy has two routes. Ask
  the page writer to export the waiting copy into its folder on the record branch and push it, then fetch
  that branch. Or read the item back from the page. When the send check stood down on a send, this filing check is skipped for it. A copy that
  cannot be read blocks nothing; a systemMessage starts "Feedback guard: page filing not checked", and
  the send check decides alone (rulings fb-1312-1 and fb-1313-1, the owner's grant for this check; fb-1311-3,
  verify each filing on origin or by read-back). Cost: one `git rev-parse` and one `git grep` of the copy's
  items, inside the Stop process. They run once per Stop with an open page item whose send is proved and
  whose number no read-back returns (unmeasured). The read-back uses the transcript read Pages makes. No file written,
  no process left running. Risk kind: likely risk. Landed 2026-11-02. Known gap: it proves that item n exists in the copy
  or on the page, not that this answer was filed on it.
- **Page answer clears a queued send.** A page item whose send to the page writer was only queued stays refused until
  its target sends a later message. The page writer may instead answer the item on the page, so an answer after the
  owner's message clears the queued send too. The page shows item n answered when a row with that `n` has status
  `closed` or a non-empty `reply`, and a `replied` or `closed` time at or after the owner's message (Z or an offset
  such as -06:00, both read as instants; a time with no zone reads as UTC). A row with a `waits` key counts only when
  closed, by its `closed` time, since the writer moves `replied` on a change of `waits` too
  (`skills/waiting-page/stale_pages.py` distrusts it there). There are three sources for that answer: a read-back of the page's `items` after the
  message; the waiting copy on `origin/<record branch>` (the same parse that proves the filing, read as of the last
  fetch); and, when the copy's tip holds no item n, the commits after the message that touched its file, since an
  export deletes a closed item and its answer sits in the deleted file's parent (the history read that proves the
  filing). A chat answer to a page item takes the same clearing. The clearing fails closed: no copy, an unreadable copy or
  history, an unparseable time, an answer with no time or an unknown owner time leave the item refused, where the
  filing check passes on an unreadable copy. An answer with no send clears nothing. In a repo that has a page, the sentence about the queued send in a page
  item's refusal names the route. A repo item's refusal does not, since it has no page. Cost: a
  held-send refusal in a repo with a page starts the one `git grep` of the copy's items (cached for the Stop) and, for
  each distinct owner time whose tip lacks item n, the history read: two starts (read by `case_held_refusal_git_starts_match_the_docs` in
  `hooks/test_feedback_inbox.py`), cached by time and shared with the filing check. Measured by
  `case_held_refusal_git_starts_match_the_docs` in `hooks/test_feedback_inbox.py`: the tip holds item n, 1 start; a
  deleted answer, 3; a read-back that answers first, 0. The bound, read by `case_held_refusal_git_starts_match_the_docs`
  in `hooks/test_feedback_inbox.py`, is one grep plus two starts per distinct owner time. Each waits at most 10 s
  (`ruling_home.GIT_TIMEOUT`). The room after the repeat check's call (one full hang stop, 80 s) holds 54 s of reads; with
  every start timing out, the reads of one owner time are enough to pass that room, and each further owner time adds
  more, so the room does not hold in that worst case. Accepted: it needs every start at its limit and the repeat call at
  its full wait, and the room is itself unmeasured. The transcript is already loaded. No process, file, log or timer.
  Risk kind: named incident: items 1040, 1112, 1077, 1078, 1086 and 1030 blocked the coordinator's Stop
  from about 14:20 CST on Dec 11, 2026 after the page writer had answered them. Ask: owner, 16:20 CST Dec 11, 2026,
  "approved to land this right now" (typed in the coordinator chat). Cases: `hooks/test_feedback_inbox.py`, the
  `queued_page_send` and `queued_send` cases. Known gap: an unreadable copy sets the "page filing not checked"
  systemMessage on a held refusal too, though the filing check did not run.
- **Repeats.** A model matches each new item's owner message, by meaning, against older feedback and
  work, so the owner's words meet the code's names ("carousel" for code that says "wheel") with no
  glossary to keep up. It runs in the Stop guard, on every Stop including `stop_hook_active`. New
  items are well-formed, open items whose ids the turn state's `judged` list lacks; a state file
  from before the key counts the items already there as judged. One call per Stop covers all of
  them, through `decision_watch.invoke_model` (`haiku`, no effort; the Stop hook's
  timeout is the `command-hook-timeout` row, 600 s, by ruling 86e, owner, 01:38 CST Dec 4, 2026: "86e approved and we follow up later"). The call's limit is that row less one full hang stop and less the time since the Stop started (decision `outsider-fixed-numbers`, section Judge limits). A timeout leaves a note that repeats were not checked, and the app's own cut leaves none. For that reason the call ends before the app's cut. Each candidate is cut to 300 characters. There are at most 400 candidates, roadmap first. Each
  source has its own share, so one cannot crowd out the rest: 200 roadmap steps, 100 backlog lines,
  100 inbox blocks. Within a source the share keeps the front: roadmap steps not marked done come
  first, todo and notes lines go newest (last) line first, and inbox blocks newest first. The sources are: steps at `refs/remotes/origin/roadmap` (one `git grep`,
  never fetched); the layout's debt, todo and notes files in the working tree; this inbox's
  blocks. They also include the blocks of the 50 newest other inboxes whose sidecar
  `<sid>.inbox.repo` holds a folder at or under the repo root. Capture writes that sidecar once per
  session, when its cwd is in a repo. It walks up for `.git` and starts no process. The model names
  at most one candidate per item. Each item has its own candidate list: the judge drops the step,
  debt, todo or notes file the item's home names (every line of a todo or notes file) and the item's own
  owner-message block, even when two blocks share a minute (ruling 2026-11-11 13:03 CST,
  restart plan R38). Another message of the same Stop, and the same text in another session's
  inbox, stay candidates. An item with no candidate left is not asked. A hit appends ` repeats <ref>`
  to the item line (one inbox rewrite through a temp file) and prints one systemMessage line. A mark
  never blocks the turn. A line that cannot be found is reported as not marked. The session merges
  the work or drops the mark. A dropped mark is not judged again. A model error or odd answer marks nothing and adds one
  systemMessage line. The items count as judged, so there is no retry loop. Cost: a Stop with no new
  item or no candidate makes no call. Otherwise it makes one call, one `git grep` and one rev-parse (unmeasured).
  It lists the handoffs folder and reads one sidecar per inbox there. It writes the turn state, and
  on a hit the inbox. Capture adds one small file per session and no process (unmeasured). Risk kind: named
  incident. On 2026-11-01 17:44 CST the owner said "carousel" in a repo whose code said "wheel", and
  nothing matched the repeat. Ruling 2026-11-01 17:57 CST: a model's meaning match, no glossary.
  Landed 2026-11-01. Known gaps: inboxes from before the sidecar are not searched. Item ids
  `fb-HHMM-n` can recur after a day, and a recurring id counts as judged, so its item is not judged. A cloud container
  starts with no old inboxes, so there the roadmap and backlog do the work. Outside a repo only this
  inbox's blocks are candidates. A session whose cwd is a linked worktree has its own top level, so
  inboxes bind per worktree, not per repo. A session's cwd is usually the primary checkout.
- **Closing an item.** An item closes when its inbox line gains `[closed]`, after its work is done or its
  home holds it for good. An item is closed by `[closed]` as a whole token after the home, with trailing
  text allowed, or by `[closed]` at the line end. The guard stops asking for a closed standing id in the
  handoff. A closed note
  needs a home: a file some branch tracks, `step:<slug>` (the file `roadmap/data/steps/<slug>.json` on
  some branch, read by `ruling_home.value_resolves`), `page:<n>`, or `not-a-grant`. `noted` and
  `process-only` are no home for a closed note. A closed question homed to `answered` is never checked. Risk kind: likely risk. F88
  (a closed item with no step, record or answer behind it) is the related incident, not a measured one.
  Landed 2026-11-02. Cost: the home reads of the guard bullet above, inside the Stop process. No file written. When the folder is in no repo, the check
  passes and a systemMessage names the closed note homes.
- **An answered question needs a reply.** An open `[question] -> answered` item blocks the Stop when the transcript shows no assistant text after the owner's message that holds the question. Any text counts: no model judges whether it answers. The Stop payload's last reply counts too. A closed item is not checked. A missing or unreadable transcript passes. Mistake: a session marks a question answered and sends no answer, so the owner never gets it. Risk kind: likely risk (roadmap step `answered-mark-needs-sent-reply`, relayed and not measured). Cost: one transcript read per Stop that holds such an item, shared with the page check's, not pinned. No process, file or timer.
- **The audit hold defers the block.** While the compaction-audit hold reads held (`reread_check.audit_held`), the Stop prints the reasons as a systemMessage that says it defers them, and it blocks nothing, because the hold refuses the Edits and sends that would file the items (owner, 11:26 CST Dec 1, 2026, on "The better route: during the hold, the Stop check prints a reminder and does not block. No guard opens at all. The cost is that items get filed up to 20 minutes later.": "yes thats fine approved"). The burst set stays in the turns file, so after the hold opens, the first Stop blocks. Cost: at most one flag-file read per Stop, and a transcript read only while the flag reads sent.
- **No silent loss.** A malformed item line is a block reason, never a crash. If capture cannot write a
  message, the hook tells the session, so it jots the message by hand.
- **Compaction.** The compact hook lists open item ids.

Kind: process
Home: hooks/local_time.py
