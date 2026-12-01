# Records page conflict: refuter verdict (Opus, 09:03 CST Dec 1, 2026)

Question (Sim Manager, with the owner's 08:59 CST Dec 1 idea): how to stop the built records page from voiding a finished ready pass. Owner's words: "is this a good case for having records on its own kind of branch as well kind of like roadmap rather than having them on main? or is that too large of a lift and there's easier ways to solve this? maybe ask a refuter?"

Verdict: REVISE the lean (b'). A cheaper route keeps the finished pass.

Premises the refuter checked:
- A page-only conflict is refused before any heal runs: refuse_bad_pr refuses CONFLICTING at merge/merge.py:3188 (called :6348); holds_base refuses any conflict at :2708 (called :6378); records_proof (:2623) is reached later (:6525), detects the page-only conflict (:2631-2637) but returns "stale"; its comment at :2640 says the heal is "never pushed".
- Decision records-index-at-merge line 49 ("When only the page conflicts with the base, the tool rebuilds it on the merged tree. That heal is unchanged.") FAILS as written: the run refuses. Rewrite the record with the fix.
- b' still costs a full new run: the records-only CI skip needs the change since the green head to be docs/records.md alone (.github/scripts/ci-scope.sh:26, :283); a pushed base merge brings other files.

Simpler route (three-commit heal), on a page-only conflict at confirm:
1. a page-only commit that sets the head's page to the base's page;
2. a merge of the base (now a clean merge by git's own definition);
3. a page-only commit with the rebuilt page.
proven_head (:6219) already carries the green proof over each: page_only (:2481) accepts any page content, base_merge_commit (:6195) accepts a clean merge. No new proof run, no edit to the proof check. Acts: let the refusals at :3188 and :2708 through when the conflicted paths are exactly docs/records.md (one helper, used by the --ready path draft_step :6121 too); then run the existing heal_page (:6285).
Gives up against b': the merged head gets no run of its own; its proof is the existing rule that a clean merge carries the run. If the owner reads commit 1 as dodging the "edited merge" bar in base_merge_commit's docstring, it needs his word.

Other options:
- b (treat as clean): GitHub's merge call still refuses a conflicting head; server-side merge ignores merge=union (decision notes-merge-union).
- c (leave): keeps losing passes.
- Rebuild on main after merge: fails rule git-main-only-by-pr.
- d1 (the built page leaves main): about 49 files, mostly tests; readers: merge/merge.py:2476 and :2631, hooks/guard_merge.py:744, .github/scripts/ci-scope.sh:304, bin/ci-job:830, lint/stale_cites.py:175, lint/layout.json:51 (every repo's layout); agents/reviewer.md:91 tells reviewers to grep docs/records.md. The aligned probe survives.
- d2 (record files leave main): 123+ files cite docs/decisions or docs/debts (283 decision, 270 debt files); breaks the aligned probe (lint/compliance_probes.py:1616 reads rules and records in one base...head diff) and checkout readers. Too large.

Not checked by the refuter: PR 4119's 1,710 s figure.
