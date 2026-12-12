# One shared helper for hook messages against Anthropic's 10,000-character cap (brief, then plan)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Read docs/map/ first.

Prior work, read whole first (outside the repo): C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-output-cap-audit.md (today's audit: which hooks can pass the cap, with file and line). Also on branch origin/outsider-fixed-numbers, if it exists: the decision record `outsider-fixed-numbers` and hooks/limits.json (the one data file for outsider numbers, being built now; the cap's value must come from its reader, never a second literal).

The outsider fact (https://code.claude.com/docs/en/hooks.md): a hook's additionalContext, systemMessage and initialUserMessage strings, and its plain stdout, are capped at 10,000 characters, with no setting; over the cap the session gets a file path and a preview of up to the first 2,000 characters. Whether a Stop `{"decision":"block","reason"}` and a PreToolUse `permissionDecisionReason` are covered is not stated.

The owner's words, US Central, Dec 2, 2026:
- 13:25, on the cap: "ah i see -- this is probably still a worthwhile number to keep tucked away somehwere cuz im sure its applicable somewhere of ours?"
- 13:29: "yeah agreed and i wonder if that also means we need to ensure what already is there abides well by this too what if there's alrdy real problems from this guy?"
- 13:52, on the option "one shared helper that every hook sends its message through. Past the cap it keeps the remedy lines and says how many items it left out. A test fails any hook that skips it. The number comes from the one data file.": "the helper for sure osunds valuable as a one source of truth for knowing what the rule sets so that way we're not blindly/unknowningly missing details yano" and "id send a plan/refute pair first tho"
- 13:52, on the audit's "no hook message measured over 10,000 characters today": "but aren't some of our hooks an inclusion of like actual prose underneath it dynamically so if the hook itself isn't part of what the hook willl dynamically include might push it over? or no"
- 10:27, the fixed-numbers ruling: the only fixed numbers are ones an outsider enforces on us; noted in one referenceable place that others point to.

Task: plan the helper and its proof.
1. Settle the unknown first, by measure or by source: are the block-reason and permissionDecisionReason channels cut at 10,000 too? Say how to find out cheaply (the docs, the app's changelog, or one bounded local test that emits a long reason and reads what the session receives), and what the plan does while it is unknown.
2. Measure the dynamic parts the audit left unmeasured: for each hook that joins a list, quotes a file or prints a model's reason, say the largest real output you can find or derive (guard.log, saved hook outputs, a dry call of the function with real inputs where that is read-only), and which have already passed 10,000 in practice. Name what cannot be measured without running a hook.
3. Design the one home: where the helper lives, its signature, what it does past the cap (which lines it keeps: the remedy and the override line must survive; how it says what it left out; whether it writes the full text to a file and names the path), and how each emitter calls it (Python hooks, the shell script hooks/session_start.sh, JSON emitters). One home per capability: extend an existing emit function if one exists; name it.
4. The check that keeps it true: a test or lint that fails a registered hook whose emit path skips the helper. Scan with the language's own parser. Red first. Say what a false alarm would look like.
5. Order and size: the smallest first change that removes the highest risk (hooks/feedback_guard.py:1791), then the rest; which lane files conflict with the fixed-numbers build on branch outsider-fixed-numbers.
6. Simpler routes to weigh and reject or adopt: cap each list at its source instead of at the emit point; shorten the messages; do nothing but the data-file row.
Add nothing beyond the owner's words; where they do not decide, list the question with options and a recommendation.

Report at most 40 lines: the channel answer, the measured sizes, the design, the check, the order, risks, open questions.

## Plan, word for word

(Added to the brief at 13:58, sent to the planner mid-run: the owner's words at 13:56 CST Dec 2: "exactly, which is probably why the hook itself shd always just contain the pointer rather than full msg when it can, but im srue sometimes its even more nuanced than that where its actually generating the text on the fly". Weigh this as a design route: a hook message carries the remedy and a pointer to the long part. Related open ledger item: "Feedback inbox has no named reader for pruning and none is mechanized", owner asked 16:32 Nov 28.)

The plan is ready, and it changes the first target. Claude Code does not cut the Stop block reason (hooks/feedback_guard.py:1791) at 10,000. What it does cut is `systemMessage`, and the feedback guard's hold path joins every reason into that field.

**Premises** (each with where it came from)
- The cap covers additionalContext, systemMessage, initialUserMessage and plain stdout (outsider doc). **Holds.** The doc says nothing on the Stop block reason or permissionDecisionReason.
- Those two channels are unknown (brief). **Fails: they are not cut at 10,000.** In the 2.1.319 bundle, the 10,000-character persist step is called only for the four fields above. A Stop reason becomes `blockingError` untouched, and a deny passes `hookPermissionDecisionReason` untouched. On 2.1.330, a 5,280-character feedback block arrived whole, on one line. That also shows a second table in the bundle (reason 2,000 characters or 20 lines) does not bind our settings.json hooks. That table skips hooks marked `personal`, and settings hooks are marked so. The 2.1.330 code itself was not read.
- :1791 is the highest risk (audit). **Fails.** The capped risk is the same file's systemMessage, at :1784 and :1787-1788 (the hold path).
- No hook has passed 10,000 (audit). **Holds on recent versions:** across 250 transcripts, our largest was 5,280. **Fails in history:** a 16,130-character Stop block on 2.1.275 (that hook is gone) and a 6,865-character systemMessage on 2.1.271. The second one is fixed at its source: `collect_merges` now prints only `#N` labels (hooks/decision_watch.py:1018-1028).
- One data file holds the number (owner 10:27). **Holds,** but only on branch `outsider-fixed-numbers`, not yet merged. Its `hook-text-chars` row is there.

**Measured sizes** (no hook was run)
- Feedback guard: real maximum 5,280 characters, 38 items, about 139 characters per item, so 10,000 is reached at about 72 open problems. A read-only `problems()` call on the three largest inboxes (77 to 123 blocks) gave 0 to 2 problems without the git checks. The git-backed checks could not be measured without running the hook.
- session_start.sh: 2,279 characters, 18 lines, local. Cloud is unmeasured.
- guard.log clips each line at about 230 characters, so it cannot show a size.
- Unmeasured without running a hook: stall_watch rows, the reorient id lists, mail.render, the guard list refusals, and the five hooks that print a model's reason.

**Design**
- **Where:** new module `hooks/hook_text.py`.
  - `fit(head, items, tail, pointer)` keeps head and tail whole and keeps items in order while they fit. It then adds "N more left out; read <pointer>". The tail holds the remedy, the override line and `COMPLY_TAIL`.
  - `emit(payload)` is the only stdout writer. It fits only the fields the row covers. The cap comes from `limits.rows()`, plus a new `fields` key on the row; the reader already accepts unknown keys. Cutting block or deny reasons at 10,000 would be a number of ours, which the 10:27 ruling bars.
- **Existing homes call it:** `report_guard.emit_stop` (lint/report_guard.py:341), which covers feedback_guard through :1730, and `guard_core.refuse`, both the reason and `lift_notice` (hooks/guard_core.py:2440-2463). session_start.sh pipes its stdout through `hook_text.py`; it already starts Python at :33.
- **Pointers where a source already exists** (owner 13:56): the inbox path (:1743, item ids in place of the quoted line at :1110), the handoff path, stall job files, `get_session` for the roster, and the session-tiers record for the 2,709-character tier line.
- **Text made on the fly has no source,** so `fit` bounds it: report_guard reasons, the five model reasons, guard_handoff:280, guard_merge:4000, and the feedback guard's git-backed checks.

**The check**
- Widen the existing ast scan (`StopBlockEmitRouting`, lint/test_report_guard_correction.py:291) to all 23 registered scripts and all their stdout calls (42 today). Not the 82-file import closure.
- A false alarm would be a print that only runs in a script's command-line mode, for example among precompact_handoff's 6 stdout calls. Each gets a reason in an exempt table, the way `NON_REPLY_BLOCKS` works.
- Pair it with an outcome test (P1): 147 real items stay at or under the cap, keep the tail, and say "N more left out"; a 9,999-character text passes unchanged (P8, P11). Red first through `bin/red-run`, failing for the named cause (P2, P3).

**Order**
1. One bounded local test with `claude -p --settings` that sends a 12,000-character deny, block and additionalContext (the additionalContext is the control). It costs one model call, so it needs your go. It settles whether a deny whose stdout passes 10,000 still parses, or fails open.
2. Once the branch merges: the helper, plus feedback_guard :1784/:1787 and emit_stop.
3. `refuse`.
4. The rest, then the widened scan.

Files that clash with `outsider-fixed-numbers`: hooks/limits.json, GLOSSARY.md, and docs/catalog.md, which is rebuilt, never union-merged (M7).

**Simpler routes**
- Capping each list at its source would need one number per site, which the ruling bars. I keep only the part that swaps a quote for an id.
- Shortening the messages: only fixed prose that already has a record to point to.
- The data-file row alone is not enough, because the hold path grows with no bound.
- Pruning the inbox (ledger item from 16:32 Nov 28) cuts what each Stop reads and the old bad lines, but not the number of unfiled items. It stays separate and still has no named reader.

**Risks:** a deny over 10,000 may fail open (act 1 answers this); an exempt table that only grows; Claude Code moving the cap to more fields.

**Open questions**
- Should `fit` write generated text to a new file? (a) No: blocking checks re-run at every Stop, so the next batch shows then. (b) Yes, and name the reader. **I recommend (a).**
- Should the 12,000-character test run now, with one model call? **I recommend yes.**
