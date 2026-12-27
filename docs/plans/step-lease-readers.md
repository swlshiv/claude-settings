# Plan: find a session by lease or branch, not by tag

Step `session-tags-retired-readers-rest`. Read at main `e94f72c74`.

Refuter: refuter opus, 2026-12-20, revise (run ae236043a6df72406)

Rule for every slice: a new key refuses at least what the tag read refuses, except the losses named in decision `agent-model-cap` (What a lane start is). Each other reader keeps its tag read beside the new key until slice 7. Each slice rewrites its own refusal remedies and docs. Each new case is red first.

## Slices

1. A lane takes `lease/step-<slug>` with its topic at start and gives it back at close-out: the `bin/lane-start` prompt, the lane brief template and `docs/decisions/lease.md`. It blocks only the lease parts of slices 3 and 5. A lane started without `bin/lane-start` takes no lease, so slice 3 adds the take line to the brief or keeps such a lane known by its branch. Merged in PR 5134 (the lane's lease take).
2. A start call is read from its `Lane brief:` line and `source_url`: `is_lane_create_session`, `_step_call`, `_step_subject`, `created_sessions`. Its tag reads are gone (decision `agent-model-cap`, What a lane start is).
3. Another session is found by its step lease: `step_dup_hit`, `brief_hit` on send, `archive_hit`. A lease read that cannot finish refuses. First measure whether a cloud payload's id equals the id `lease take` stores. Merged in PR 5208 (step-lease reads).
4. A session judges itself by branch or lease: `_own_record_is_lane` reads the call's checkout (`_checkout_is_lane`: a `lane/` branch, the role file's step by `_lane_branch_proves`, or a step lease; the repo condition stays). It waits on no branch, and the trust card moved to slice 7. Merged in two parts: part 1 in PR 5212 (own-lane judge), and part 2 in PR 5211 (the two Stop readers). `_is_page_writer` in `lint/report_guard.py` reads `lease/triage`, and `owner_waits_gap` reads the local lease refs, with no network read on each Stop. Both read the lease alone now (slice 7).
5. The roadmap build and `merge --idle-lanes`. The live file carries no branch per session, so name who writes it and change the schema in `skills/roadmap/build.py`. After the same two branches. Part 1 is merged in PR 5213 (roadmap live steps): the roadmap build marks a step live while its step lease holds (`read_step_leases` in `skills/roadmap/build.py`). `merge --idle-lanes` and the build's own tag read are parked (ruling `own-live-file-park-and-stop-line`).
6. The remaining docs. Leave the two stale sentences of `session-tiers` that have their own roadmap step. Fold the true parts of #4639's plan first, then close #4639 and #4650.
7. Remove the tags. One command shows what is left in non-test code: `git grep -nE 'cs-(build|step|repo|topic|archive-ready)' -- hooks lint merge skills bin`. Beside test files and the mutant rows, it prints the parked code and its skill text (Left), and one comment in `lint/report_guard.py` about an agent type. `hooks/shared_names.py` still names the tool `set_session_tags` in its list of session tools. Done for `_own_record_is_lane`: it reads no tag and no new key, so the checkout reads of slice 4 are all it has. This refuses less than the tag read did: a lane whose tags do show, with no `lane/` branch, role file or step lease in the checkout judged, is no longer judged a lane there, save on a `merge --ready` that names `--role lane`. A `merge --ready` is judged by the checkout the call acts in. The other readers judge the call's folder.

Lands before slice 7: the lease command fetches a hat's tracking ref after its own take, give back or lift (decision `lease`).

Slice 7, the archive guard: `archive_hit` judges every cloud record by its work and reads no tag (decision `session-tiers`). `step_dup_hit` and `brief_hit` read no tags either. Each of the three takes a target's work from its step lease, else from the start call in this transcript, read as its brief line and `source_url` (`_target_work`).

## Closed and left

Closed: the tag reads of start calls. `is_lane_create_session` reads the brief marker only. `created_sessions` holds (step, repo, Topic) per start, from the brief line and `source_url`. `step_dup_hit`, `brief_hit` and `topic_hit` read no tag. `lane_repo_tag_hit` and rule `lane-repo-tag` are removed. `lane-start-settings` checks that `source_url` is present. The Stop report guard (`lint/report_guard.py`) reads no tag: a session is a lane when its checkout is on a `lane/` branch, and its parent id comes from its own `get_session` record. The load brake (`hooks/guard_load_brake.py`) reads no tag: it brakes agents and starts, and no lane session's own light calls.

The guards read no tag of any record. `_scan` in `hooks/own_session.py` returns one record: the newest `get_session` result of the session itself. `target_roster_hit` counts each id that `sessions_seen` returns, and the sender's parent. The tag names left `hooks/shared_names.py`.

Left, still read as tags: `merge --idle-lanes` and `skills/roadmap/build.py`, which hold their own tag names. Both are parked by ruling `own-live-file-park-and-stop-line`.

## Picks that keep what main does

- The load brake's tag check is deleted: no start writes the tag it read. A local lane that another session started stops at Full by the app's own record of the start (decision `machine-load-brake`, Started sessions).
- A lane dropped for a bad slug still prints an unknown line.
- An untagged lane is still listed as before.
- The slice 7 read is a command, with no new CI check.

## Open

- None. The trust-card guard (`trust_card_hit`) refuses every session and reads no tag (owner, 13:24 CST Dec 23, 2026, page item 1260 option a).
