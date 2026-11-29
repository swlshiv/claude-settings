PARTIAL, as one plan in three lanes plus a set of owner-ruled closes. Main is still real on every item. Two premises fail, and both point to simpler routes. No owner question is blocking.

**Premises** (the facts this plan rests on; kind in brackets):
- [read] Main reads the labels `held`, `parked`, `replaced` and `batch`. HOLDS at merge/merge.py:6851-6852 and pr_event_label :6879. The queue's line numbers are stale: it cites :6910, :6943, :5559 and :5575; main has :6851, :6879, close_replaced :5500 and reopen_dropped :5560.
- [read] Nothing writes these labels. HOLDS: merge.py only reads them, at :6980 and :7020. Note batch-label-setter-missing says the same.
- [read] None of these labels exists on GitHub. UNKNOWN: my brief names no label-list read. PRs 3252, 3478, 3097, 3489 and 3304 are all open and carry no labels (REST, 21:5x CST).
- [read] An open PR labelled `replaced` needs a `Waits on:` line, or the ledger shows it red. HOLDS at docs/decisions/pr-ledger.md:66 and merge.py:6922.
- [ruling] The tool rewrites the labels on each read, lane lint included (owner, 18:50 CST). HOLDS. But pr-ledger.md:26 still says lane lint "stays read-only" (coordinator, Nov 10). That line FAILS: an owner ruling outranks it, and lane lint already writes at merge.py:4311 and :4316. Rewrite the line in place.
- [read] "PR 3252 writes `batch`." FAILS as a route. It is a draft on a Nov 18 base. It adds lines to docs/debts/notes.md, which now takes deletes only (merge practice M7, one file per note). It needs a settings.json allow entry that waits on owner item 618. **Simpler route:** the label sync sets `batch` whenever is_integration_pr is true (BATCH_PREFIX, merge.py:7811-7817). It keeps 3252's `Host.add_label` (REST POST issues/N/labels). The new PR's body says `Replaces #3252`, so close_replaced closes 3252 for us.
- [assumed] GitHub's add-labels call creates a missing label. UNKNOWN. The plan does not depend on it (see `ensure_labels` in Lane A).
- [read] Hand closes go through the GitHub MCP tool. HOLDS at docs/decisions/session-tiers.md:87.
- [read] Commit 87d50cf0dd supersedes PR 3489. HOLDS: it is an ancestor of origin/main.
- [read] The shared prior-work brief line exists. HOLDS at skills/project-ops/templates/brief.md:18.
- [read] "One path-to-type map in one constant." The homes already exist. Records: is_doc (merge.py:8067). Screens: SCREEN_SUFFIXES (lint/compliance_probes.py:163), built on UI_SUFFIXES (lint/ui_suffixes.py:4). Plumbing is everything else. The new map must import these, never copy them.

**1. Items** (failure class for all: defect to fix, unless the item says otherwise)
- **Item 1, create the labels.** Real: there is no create call in merge.py. Fix: `PR_LABELS`, one dict of name → (color, description) covering the hold labels, `batch`, `wontfix` and the three type labels. Each `name` field points at PR_HOLD_LABELS and PR_BATCH_LABEL, never a copy. `ensure_labels(host)` makes one paged GET of the repo's labels, then POSTs only the missing ones. This covers item 8 too: it runs in any repo, with no per-repo setup and no hand step. Red test: a fake host with no labels gets one POST per missing name, and a second run sends none.
- **Item 2, mark replaced PRs.** Real: close_replaced at merge.py:5500-5509 adds no label. Fix: after it closes a PR, add `replaced`. **New finding:** reopen_dropped (:5560) must then remove `replaced`. Otherwise a reopened lane reads as having no next act, shown red (:6922). The close comment at :5506 also tells anyone who reopens by hand to remove the label. Red tests: in CloseReplaced (merge/test_merge.py:7542), the closed PR carries `replaced`. In ReplacedAtHandIn (merge/test_lane_lint.py:7363), the reopened lane does not, and the ledger shows its real next act.
- **Item 2b, `batch`.** Covered by the sync in item 7: an integration PR gets `batch`. Note batch-label-setter-missing is deleted in the same PR. Red test: lane lint on a `batch-*` head adds `batch`, and a lane head gets none.
- **Item 3, `wontfix` on a deliberate close.** A rule text, not code. Add one line to the hand-close sentence at session-tiers.md:87: add `wontfix` and a comment naming the ruling. Proof: the review reads the line. No test, because no check is added.
- **Item 4, scan rule.** Records only. Add the one-line form for `replaced` and `wontfix` closes to docs/decisions/spawn-searches-existing-builds.md and skills/project-ops/templates/brief.md:18. No check.
- **Item 5, no check on unlabelled closes.** Write a note at docs/notes/unlabelled-close-no-check.md. There is no incident yet (rule building-guard-needs-incident), so no guard.
- **Item 6, first use.** Owner acts, after Lane A merges, so `wontfix` exists everywhere. Close 3478 and 3097 as `wontfix` (owner, 17:48 CST, "yes drop"). Close 3489 and 3304 as `wontfix` (owner, 17:48 CST: held until the label scheme lands). Each gets a comment naming its ruling or commit.
- **Item 7, type labels.** Real: nothing exists. Fix: one pure `pr_types(paths)` and one `sync_labels(host, n, have, want)`. They are called at lane lint, `--ready` and `--confirm`. Each caller passes the paths it already holds: changed_paths at :3349, else pr_files at :1579, which reads every page (merge practice M4). `have` comes from a new `labels` field in Host.info (:1491), so no extra read is needed. The sync writes only the difference. Red tests: table cases for mixed, empty, renamed and test-only diffs (test practice P8). A stale `type:screens` is removed. A second run with no change writes nothing. This is the cost pin: zero writes when nothing changed (rule outcomes-mechanize-rules).
- **Record to re-point:** rewrite pr-ledger.md:26 and :94 in place, citing the owner's 18:50 CST ruling.

Test practices this plan uses:
- P1: assert the labels in the fake host's state, not a log string.
- P2: red on the named old commit 6ada05f809, through bin/red-run.
- P3: cases go through main() with the gh shim, so a red is a failed assert, never a missing name.
- P4: each failure message names one cause.

**2. Lanes**
- **Lane A** (merge/merge.py and its tests): items 1, 2, 2b and 7, with the pr-ledger rewrite. It takes all the code, because merge.py is touched by 11 open PRs (facts:867), so two lanes on it would clash. Roles: test-author, builder, one reviewer. merge/ is a guard path (merge.py:416), but no guard or check verdict changes, so the net-value test is skipped.
- **Lane B** (records only): items 3, 4 and 5. Runs in parallel with A. The template edit is outside docs/, so it is not docs-only (is_doc, :8067). It needs one reviewer, because it changes a rule's text.
- **Owner acts** (item 6) start after A merges.

**3. Owner questions:** none that the code and rulings leave open.

**4. Drop or close**
- PR 3252: closed as `replaced` by Lane A's PR. This is a departure from the queue's item 2, which had 3252 write `batch`.
- The queue's line numbers (:6910, :6943, :5559, :5575, :6922): stale, see the premises.
- The step `lane-lint-merges-main` and roadmap steps stay outside the label scheme, as the queue's item 6 already says. Triage sets their status.

**5. Risks**
- Label writes must never stop a merge or a close. A failed write prints an UNKNOWN line with its remedy (rule verification-report-unknown-reads).
- `.swift` and `.html` files read as screens through SCREEN_SUFFIXES, so a pure-logic Swift package gets `type:screens`. I chose to keep the one home over adding a second rule.
- A lane reopened by hand keeps `replaced` and shows red until someone removes it.
- On any repo, the token may lack label write access. That case is untested.
- Merge conflicts with the 11 open PRs on merge.py. Keep the edits in new functions.

Files: /Users/shivinate/Developer/claude-settings/merge/merge.py, merge/test_merge.py, merge/test_lane_lint.py, docs/decisions/pr-ledger.md, docs/decisions/session-tiers.md, docs/decisions/spawn-searches-existing-builds.md, skills/project-ops/templates/brief.md, docs/notes/batch-label-setter-missing.md (deleted), docs/notes/unlabelled-close-no-check.md (new).