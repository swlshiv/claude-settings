# The guard splits into one module per rule family

## The ruling

- **One flat module per rule family; guard.py stays the entry point.** Owner, 2026-10-12 and 2026-10-13:
  - Use flat files beside `guard.py`: `guard_core.py` and one `guard_<family>.py` for each family in `hooks/test_guard.py` `FAMILIES`. Why: the installers copy files, not folders.
  - `guard.py` stays the only entry point. Every name another file imports from `guard` keeps resolving through it.
  - Each split PR is proven by the full suite and the mutation test in CI. The case list and the kill count must not drop.

- **Family moves should be mechanizable, not one-time.** Owner, 2026-11-25 19:06 CST, relayed by the coordinating session (Sim Manager), on moving families out of `guard.py`: "is a great idea, and should be mechanizable rather than just a one time thing (also prob deduplication of guards?)"

- **Owner refused a size budget.** Owner, 2026-11-25 19:09 CST, same relay, refusing a size budget and a growth check: "if we're principled then we should just never see this kind of bloat, the gap/miss here was good practices ... the guards should've just been better split files" The refusal of a size budget stands. A check on where a rule is placed is ruled (below).

- **Owner approved merging four overlapping rule pairs.** Owner, 2026-11-25 20:53 CST, relayed by the coordinating session (Sim Manager), on merging four pairs of overlapping rules (records-page-ready into ready-mcp-mark-guard, verdict-pipe into check-tail, push-main into force-push, ask-alone into agent-model-cap): "Approved"

- **A check enforces the family rule.** Owner, 2026-12-21 23:38 CST, chat: a check, not habit, enforces that each guard rule goes in its family's module. Owner, 2026-12-22 15:15 CST (roadmap ruling `own-wrong-family-rule-fails`): a written list names each rule's family, and a check fails a rule placed against it.

- **The ask widens past guards.** Owner, 2026-12-22 15:15 CST, chat: "it probs needs to be an overarching concept more than just guards maybe even think from first principles and work ur way down into shared helpers /plans. a workflow is permitted if that helps speed"
- **The refuter checks where a plan puts new shared code.** Owner, 2026-12-23 13:29 CST: "approved", to the option "Yes (my pick)" for the question "should the agent that already challenges each plan check it too?" ("it" is where a plan says new shared code will go). It approved one line in `agents/refuter.md`.

## What it means

The lane reads the rulings this way; the owner's words are quoted above, except for the 2026-12-21 ruling and the 2026-12-22 15:15 CST roadmap ruling, which are paraphrased.

- A new rule goes in its family's module, `hooks/guard_<family>.py`. A rule with no family gets a new module and a `FAMILIES` row.
- `hooks/guard.py` is the dispatcher: the loader, `judge`, `judge_shell`, `never_lifted`, `main`, and the index lines of the rules it already lists. It takes no new rule body.
- The written list is each family module's own `Rule index:` header section. A new rule's index line goes there, not in `guard.py`. A moved rule carries its line. A renamed rule id counts as new.
- A family module may define `hit(call)` and `shell_hit(call)`. The dispatcher calls each one that exists, in `_FAMILY_MODULES` order: `hit` for every judged call, `shell_hit` once for every shell call. `hit` runs before each tool's own tail rules, so a shell call's `hit` runs before `judge_shell`. A hit refuses with `guard_core.refuse` and a literal rule id, or returns. So a new rule in a family edits that family's file only. A rule that must refuse before a rule still in `guard.py` defines `early_hit(call)`, and `judge` runs it at that point through `run_family_hits` (rule `agent-browser-file-open`, in `guard_rule9.py`, runs ahead of `agent-no-mcp-tools`).
- One exception to "a rule edits no line of `hooks/guard.py`": a rule that must run after every other shell family defines `last_shell_hit(call)`, which `judge_shell` runs through a second `run_family_hits` call at the end of its shell rules, so a call another family refuses keeps that family's rule id (rule `merge-bare-call`, in `guard_merge.py`). A new run-last rule needs its own line in that dispatch.
- No size budget guards this. `lint/rule_audit.py --base` does, on each pull request. An unreadable base fails as UNKNOWN. It fails when:
  - `hooks/guard.py` has a rule id that the merge base's `guard.py` lacks, or a rule id that is no string literal (the `code, why` table excepted).
  - A family module gains a rule id and its `Rule index:` section has no line for it.
  - A family module gains a rule id that another family's section lists, unless that family emits the id too (`subject-unread`).

Cost: one CI run per pull request, two `git` starts, no file written (`lint/test_rule_audit.py`).

- Accepted limit: a new rule listed in the wrong family's file still passes, when no other family lists its id. The reviewer judges a new index line against the family's opening sentence (`agents/reviewer.md`).
- Accepted limit: a rule still refused from `guard.py` is unjudged until it moves to its family.
- Accepted gap: a family module's rule id given as a constant name passes (`hooks/guard_load_brake.py` does this). An f-string id is caught.
- Accepted limit: a renamed module counts every old id as new.
- Accepted limit: an earlier header line that mentions "rule index" and ends in a colon hides the real `Rule index:` section.
- Accepted gap: the check does not catch a new refusal under an id that `guard.py`, or the same family module, already holds.
- Accepted limit: the check fails a revert of a family move, and a rename of a rule id in `guard.py`, because each gives `guard.py` an id that the merge base's `guard.py` lacks.
- Two rules that refuse the same act are merged into one. The lane reports each pair to the owner before it merges them.
- The answer to the widened ask. A refuter judged it on 2026-12-23 and returned revise. Only the family ruling and the plan-check ruling above are the owner's rulings. The helper part is not.
  - Rules go to their family file. A check enforces it (the family ruling above).
  - Shared helpers follow rule `building-one-home-per-capability`. The reviewer checks their placement (`agents/reviewer.md`).
  - Plans: the refuter checks where a plan puts new shared code (`agents/refuter.md`). Where plan files live is written in decision `one-layout-every-repo`.

## The mistake and its harm

- The Oct 13 split left `guard.py` at 1,852 lines. This record was deleted as done on Oct 17 (commit 706f1bc175). With no standing rule, each new rule landed in `guard.py`: 5,416 lines by Nov 8 and 8,977 on Nov 25.
- Harm: 17 open PRs edited the one file on Nov 25, and met in its rule index, its import block and its dispatch functions.

## State

- Built: the Oct split (16 `guard_*.py` modules), and the `hit` and `shell_hit` calls.
- Built: the check on new rule ids in `guard.py`, and on where a family module's new rule id is listed. The ArtifactData page rules refuse from `hit` in `guard_pages.py`.
- Merged: push-main into force-push.
- In progress: lane `guard-split` moves the families still in `guard.py` into their modules, one PR per family.
- Not covered by `hit`: a rule that no override lifts still adds its test to `never_lifted`, and a SubagentStop rule still edits `judge_stop`.

## Related

- Decision `guard-guards-mistakes-only`: what a guard is for.
- Debt `guard-split-f821-lint-gap`: the lint gap the test split left.

Kind: process
Home: hooks/guard.py
