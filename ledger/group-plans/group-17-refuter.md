**Verdict: HOLDS WITH CHANGES (revise).** The plan reaches the outcome. But three premises fail or are only partly true, and four changes alter the acts.

**Extra parts in the plan:** line 1 is the planner's own verdict ("PARTIAL… Two premises fail… No owner question is blocking"). I judged the plan without it.

**Premises that fail or are partial**
- **"Each caller passes the paths it already holds" (item 7): partial.** Lane lint calls `cross_measure` with `scope="lane"` (merge.py:4155). That scope skips `changed_paths`, which runs only for "all" or "ready" (:3397-3398). Lane lint has its own diff at :4269, but only on the pass or lifted path. In `--confirm`, the diff at :6088 runs on one branch only. `pr_files` is called only at :8034 and :8510. So at least one caller pays one more read. The plan does not state that cost, as rule outcomes-mechanize-rules (each check states its cost) requires. Name each call site and its read.
- **The owner's 18:50 ruling covers lane lint: fails as cited.** The owner's words cover type labels only (owner-decisions.md:260). The list "lane lint, --ready, --confirm" is the queue's gloss (queue.md:99). pr-ledger.md:26 is a recorded coordinator ruling that keeps lane lint read-only and gives the `batch` write its own check. Rewriting that line in place needs the owner's grant, under outcomes-stale-decision-protocol (a stale decision waits for the owner's grant). So "no owner question" is wrong. Add one: lane lint writes labels, yes or no. Lane lint already writes (:4299, :4311, :4316). That belongs in the question as an argument, but it does not replace the grant.
- **"No guard or check verdict changes" (Lane A): unknown, leaning fails.** The ledger's red rows feed the triage Stop hold (pr-ledger.md:88). Setting `batch` turns an integration PR that showed `none`, red, into `batch run` (:6916). This is not blocking, but the reviewer should know.
- **Stale cites:** ReplacedAtHandIn is at test_lane_lint.py:7280, not :7363. `is_doc` is at merge.py:8066, not :8067.
- **Holds:** the label constants at :6851-6852; `close_replaced` adds no label (:5500-5509); the red row at :6922; the hand-close line at session-tiers.md:87; commit 87d50cf0dd is an ancestor of main; the template line at brief.md:18; the note batch-label-setter-missing exists.
- **Unknown (no gh read allowed):** the repo's label list, what PR 3252 contains, owner item 618 (not found by grep), and "11 open PRs" (it comes from facts.md:867).

**Simpler routes and gaps**
1. **Screen suffixes.** Importing `SCREEN_SUFFIXES` from lint/compliance_probes.py also loads `urllib`, `rule_audit` and `layout` (lines 140-149) on every merge run. Instead, move the set into lint/ui_suffixes.py, which imports nothing, and have compliance_probes import it from there. It is still one home, and the import is cheap.
2. **`ensure_labels`.** As planned, it makes a paged GET on every run, and the plan never says where it is called. Cheaper: try the add first, and only when it fails, create the label with its description and retry. That costs no extra read when the label exists. The catch: if GitHub's add call creates a missing label by itself (unknown), the label gets no description. So verify that behaviour once before choosing.
3. **Item 6 is not an owner act, and part of it need not wait.** The 17:48 ruling makes these reversible closes a session can do (session-tiers.md:87). The queue says `wontfix` already exists here (queue.md:90; unverified). If it does, 3478 and 3097 ("yes drop") can close now. Only 3489 and 3304 wait for the label scheme.
4. **`replaced` gets two meanings.** pr-ledger.md:66 makes it a hold on an open PR. The plan adds a marker meaning on a closed PR and does not rewrite :66. A simpler route: drop `replaced` from `PR_HOLD_LABELS` (:6851). Then `reopen_dropped` needs no label strip, and the risk of a hand-reopened PR showing red goes away. It gives up the hold meaning, which nothing writes today, and needs a :66 rewrite. No `"replaced"` hold case turned up in test_merge.py.

**Files:**
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/lint/ui_suffixes.py
- /Users/shivinate/Developer/claude-settings/lint/compliance_probes.py
- /Users/shivinate/Developer/claude-settings/docs/decisions/pr-ledger.md
- /Users/shivinate/Developer/claude-settings/docs/decisions/session-tiers.md