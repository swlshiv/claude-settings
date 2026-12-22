# This repo is claude-settings

**Merges use `merge N --confirm` and never `gh pr merge`.** Never arm auto-merge by hand. Source: decision `merge-needs-current-base`.

This repo defines how Shivam works in every repo. Its rules, hooks, skills, agents and output style load in each session on each repo. This file loads only in sessions on this repo.

- Judge each change by its effect on sessions in other repos, not in this repo only.
- A gap in how Shivam works is fixed here, whichever repo's session meets it. A gap that only one repo has belongs in that repo.
- Make each edit, review and question here good enough for every session to copy.

**A subprocess stops on a hang, not on total time.** To stop a hung one, run it with `_nowindow.run_until_hang` (`git_reads.branch_ancestry` and `branch_is_ancestor` take `hang=`). A `timeout=` is only for an outsider's or the owner's number in `hooks/limits.json`. Source: decision `hang-stop`.

## Standing grants

- **Acts the cloud refuses** (owner, 2026-10-30 16:20 CDT; changed by Cockpit item 219 a,
  2026-11-04 17:44 CST, and its follow-up pick a, 17:55 CST; until withdrawn). When any repo's
  coordinator asks, a session on Shivam's computer may do three acts. It may move main to the shared
  ruleset (owner, 2026-11-11 16:43 CST, ruling r): no status check required (owner, 2026-11-15 19:08
  CST, ruling `own-all-jobs-passed-removed`: "all jobs passed has been removed as a status requirement"),
  and deletion and force-push of main blocked. This grant's acts on main do not reach swlshiv/claude-settings, whose main keeps its merge queue's required check. The ruleset may also let the repository admin role skip
  the checks on pull requests only (owner, 16:49 CST, "yes with bypass"; coordinator-relayed). It may remove main's old branch protection
  only after step merge-reads-ruleset (the merge tool reads main's ruleset) has merged, and only once
  the ruleset is on; the grant covers no removal before that step lands. (restart-plan R45, ruling c, owner 19:49 CST Nov 11; the plan says the step lands before any sweep removes old protection) It may delete a branch whose last commit is on the default branch or on an archive
  branch. A request for any other act needs his word. Sources: decision `main-branch-protection` (ruling r, the shared ruleset; the admin bypass; ruling c, the merge tool reads rulesets); branch deletes: Cockpit item 219 a (2026-11-04 17:44 CST) and its pick a (17:55 CST), named in this bullet's header.
- **Relayed yes** (owner, 2026-11-07 13:10 CST, coordinator-reported; typed in lane relayed-yes-allow,
  13:19 CST). An owner yes to merge a pull request, which a coordinator (the holder of `lease/coordinator`, hooks/lease.py)
  relays to its batch runner, is the owner's grant for that merge. The batch runner merges it with the merge tool,
  under every merge check (`settings.json` `autoMode.allow`, entry "Relayed Merge Yes"; decision
  `auto-mode-owner-acts`). A relayed yes covers only the act its relayed words name, and no other session. Owner, 2026-12-11 20:00 CST, page item 1165, how far a relayed yes reaches, options a, b, d and e ticked: the four groups are kinds that the named act may fall in, never extra acts granted: hooks, environment writes and repo-side permission changes; wider merges (any relayer and any pull request, and the flags that lift merge checks only when the relayed words name the flag); models above Sonnet, such as Fable, beside Opus; and acts that cannot be undone. The live entries stay narrow until the owner's hand edit of `settings.json`: they still refuse the check-lifting flags, and the consultant entry still refuses a yes that started at triage with no consultant. Owner, 2026-12-11 17:05 CST: a relayed yes also counts for a relayed override and a relayed Opus grant (page item 1149, option b). A relayed override counts only after a check matches its quote to one whole record the owner typed (owner, 2026-12-17 08:58 CST). An unmatched relay of an override or a held model grants nothing (decision `owner-override`, section "The owner's words only"). Cloud relays stay unruled (page item 1165, option c). Frozen-path writes and the vetoed rules stay shut to any relay (decision `owner-override`, section "Outside every override"). The role guards also stay shut to any relay: `roles-third-round-steps-up`, `builder-test-edit` and the other role guards, and the settings-write ask of `agent-model-cap` (decision `owner-override`, the 2026-10-18 16:25 CDT line). The owner's
  consultant (the holder of `lease/consultant`) may also relay a yes to a batch runner (entry "Consultant
  Relayed Merge Yes"). The entry has two paths. Direct: the owner typed `i want the allow rule` in batch
  runner 12's chat at 11:18 CST on 2026-11-15, which covers a consultant relay to the batch runner.
  Through triage: the consultant relayed at 11:31 CST, through the coordinator, that the owner typed "a" at
  11:29 CST. The incident path ran from the owner to the consultant, to triage, to the runner.
  The owner's own typed words do not name the triage hop. A yes that started at triage with no consultant is
  covered too, as any relayer, under the 2026-12-11 reach. Until the owner's hand edit, the live consultant entry still refuses it. The yes binds to the head the pull request had when the consultant relayed it. That binding
  rests on the runner passing that head as `--head`, and on the classifier reading the chat. The merge tool
  accepts a live head that equals the `--head` passed, or sits on it with only a Record-claim commit,
  its revert, a page-only commit (a commit whose files are all generated pages: the records page, the catalog, or a concept page; a catalog or concept page counts only when proven, and on this path a records-only one is carried by its shape alone; owner, 09:26 CST Dec 4, 2026, "yes"; decision `records-index-at-merge`), or, on the default branch, clean merges of main. It does not check that `--head` against the relay.
  `relayed_head_holds` in `merge/merge.py` reads no review record.
- **Lane draft PR** (owner, 2026-11-12 17:19 CST; changed by owner, 12:58 CST Nov 16, "No now everyone merges",
  and 13:06 CST Nov 20, "let's lock that"; changed by owner, 14:46 CST Nov 23, 2026, ruling Q4 a; changed by owner, 14:11 CST Dec 4, 2026, ruling 100a; ready route corrected to what the merge tool does, 14:28 CST Dec 12, 2026, after the owner asked whether it needs "then gh pr ready" added; a question, not a ruling; routes: `READY_ROUTES` in `merge/merge.py`; ruling Q2). Any lane that a coordinator or another lane started may open its own draft PR. It marks that PR
  ready after its review, and again after any return to draft, by running `merge N --ready`, then marking it ready: on a computer with `gh pr ready N`, in the cloud with MCP `update_pull_request` and `draft: false`, and never marks another PR ready. It merges on whichever proof of its head arrives first: a green `all-jobs-passed` rollup, or, where main has no merge queue, a local lane-lint PASS. Where main has no merge queue, the proof may sit under the merge tool's own page-only commits (decision `records-index-at-merge`: all files generated pages; a catalog or concept page only when proven) or clean merges of main; the live head's own run must not be red or unknown. Source:
  decision `draft-until-reviewed` (every PR opens as a draft).
- **Main merge into handed-in branches** (owner, 2026-11-13 13:12 CST; until withdrawn; changed by owner,
  23:40 CST, waiting-page item 806 d; changed by owner, 14:46 CST Nov 23, 2026, ruling Q4 a). The batch runner may push a plain merge of main into a handed-in draft PR, with no clock rule. A ready PR takes no push: it returns to draft first, and main merges into it only on a conflict. A lane that pushes again to a handed-in draft branch says so first. No rebase,
  no force push. A conflict that changes behaviour goes back to the coordinator. Each new head gets a fix
  verifier and a fresh review log, except a clean merge of main, which takes none (decision `pr-review-record`,
  the review record). Source: decision `standing-merge-grant`.
- **Overlaps between lane branches** (owner, 2026-11-13 14:17 CST, typed in runner 10's chat: "you have a
  standing grant to act on overlaps by me, owner"). The batch runner may act on overlaps between lane branches.
  Runner 10 reads that as a plain merge of one lane's head into another lane's branch, under the limits of the
  bullet above. owner, 2026-12-21 20:03 CST, confirmed that reading for batch runners only, relayed, typed "for batch runnners? yes" (record `own-overlap-grant-plain-merge-batch-runners` in `roadmap/rulings/` on `origin/roadmap`). Source: decision `standing-merge-grant`.
- **Merge in any repo** (owner, 2026-11-15 23:43 CST): any session may merge a PR in any of the owner's repos with the merge tool, under every merge check. The grant covers that wording only (ruling own-913-a-merge-any-repo-grant-line, owner, 2026-11-16 13:34 CST).
- **Haiku measurement probes** (owner, 2026-12-04 23:12 CST, owner's chat; until withdrawn; typed: "u never need to ask me for such probes man go approved"). Any session may run, without asking the owner first, a short `claude -p` run on the owner's own login with model Haiku, which loads a throwaway mod or plugin through `--plugin-dir` from a scratch folder. Its only purpose is to measure how Claude Code behaves. Run a few such runs per question, each killed within 2 minutes. The run installs nothing into `~/.claude`, changes no setting, and sends nothing to anyone except its one model call. A script with no model call is not this grant. This is a standing grant for that Haiku spend under the keep-going rule (`parallelism-keep-going`). It covers no other model, account, setting or act.
- **Re-queue a dropped pull request** (owner, 2026-12-12 23:21 CST, relayed in a lane brief; typed: "Why is requeing it my call? you shd just know to have requed it ?"; filing approved at 23:24 CST: "agreed good"). A local session re-queues its own pull request that the merge queue dropped for a failed check or a merge conflict, with the merge tool, under every merge check, once its fix passes, with no ask. It covers only that session's own pull request, and only after its fix passes. It covers no hand dequeue, no cloud session, and no other act.
- **Update session-board** (owner, 2026-12-21 23:12 CST; until withdrawn; typed: "standing grant that u can update that", answering the pick "once it merges, I run claude plugin update session-board@claude-settings"). A local session may run `claude plugin update session-board@claude-settings` after a session-board change merges, with no ask. It covers no other plugin, command or setting.
