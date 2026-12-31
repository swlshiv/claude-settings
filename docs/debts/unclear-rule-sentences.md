# Sentences in governing text that read two ways

- **What.** The plain rewrite left these sentences as they were, because each has two readings. Each needs the code, a record or the owner to pick one. Delete a sentence from the list when it is fixed.
- **Where.** The files named in the list below.
- **Decision.** `speak-rule-reads-one-way` (a rule sentence reads one way).
- **Also not rewritten.** Main was changing these files while the rewrite waited to merge, so they keep main's text: `.claude/rules/hooks.md`, `agents/refuter.md`, `docs/decisions/ci-job-caps.md`, `docs/decisions/draft-until-reviewed.md`, `docs/decisions/lane-brief-from-step.md`, `docs/decisions/lease.md`, `docs/decisions/machine-load-brake.md`, `docs/decisions/page-moves-off-claude-artifacts.md`, `docs/decisions/plan-refuter.md`, `docs/decisions/precompact-handoff.md`, `docs/decisions/question-form.md`, `docs/decisions/session-messages.md`, `docs/decisions/session-tiers.md`, `docs/decisions/strict-run.md`, `skills/ci-hygiene/SKILL.md`, `skills/ios-apps/SKILL.md`, `skills/waiting-page/SKILL.md`, `skills/waiting-page/host/README.md`. Rewrite their hard sentences in a later pull request.
- **Retire.** The list is empty. No test reads what a sentence means, so the close needs a `Retire-run:` cite.

```text
## `.claude/rules/ci.md`

- Sentence: Not all their suites run there.
  - Reading A: "there" is both the pull request run and the merge queue run: in each, the two shard 1 jobs run only some of their suites.
  - Reading B: "there" is the pull request run of a base with a merge queue (where `pr_full` is `false`), the case the sentence before names.

## `CLAUDE.md`

- Sentence: A failed read stays UNKNOWN and refuses.
  - Reading A: If the read of main's run (red or green) fails, the merge is refused, even though a PR may merge onto a red main.
  - Reading B: If a read fails, only the act that depends on a known result is refused, such as moving `stable` or a merge check on the PR's own run. A merge onto main is not blocked just because main's state is unknown.
- Sentence: Never dry-run a refusal list.(anchor  rule:verification-never-dry-run-refusal-list )
  - Reading A: Do not test a list of refused commands with a dry run. A dry run does not prove the refusal, so test the list another way, for example by driving the guard.
  - Reading B: Never try the commands on a refusal list to see whether they are refused, not even as a dry run.
- Sentence: If this repo lints markdown, give every published number and path a checked reader.(anchor  rule:verification-checked-reader-for-numbers )
  - Reading A: Every published number and path needs an automated check that reads it and fails when it is wrong or stale.
  - Reading B: Every published number and path needs some reader (code, script or generator) that uses it, and that reader is itself tested.

## `agents/design-reviewer.md`

- Sentence: A difference is a finding unless the mockup's notes or an owner ruling moved it.
  - Reading A: 'Moved it' means the notes or a ruling changed what that part should be, so any such change excuses the difference.
  - Reading B: 'Moved it' means the notes or a ruling relocated that part (a change of position only).

## `agents/designer.md`

- Sentence: As a blind designer, never open `~/.claude/docs/design/repo-colours.json` or `README.md`, any other file in `~/.claude/docs/design/`, the repo's token files, style sheets, design spec or mockups, or run `repo_colour.py`.
  - Reading A: 'Any other file' means any file there except `tokens.md`, so a blind designer may not open `principles.md` or `layout.md`, although 'Before you draw, read these' lists them with no blind exception.
  - Reading B: 'Any other file' means any file there that the agent file does not tell the designer to read, so `tokens.md`, `principles.md` and `layout.md` stay allowed.

## `agents/reviewer.md`

- Sentence: A design-reviewer FAIL or PARTIAL still keeps it open.
  - Reading A: "it" is the review: a fix verifier PASS does not end review while a design-reviewer FAIL or PARTIAL stands.
  - Reading B: "it" is the finding or the pull request: the design finding stays open, or the pull request stays unmerged.
- Sentence: A main refusal that the change turns into an ask is one: a weaker refusal.
  - Reading A: "one" is a safety hole, the kind the sentence before names.
  - Reading B: "one" is a worse finding.

## `docs/decisions/act-in-place.md`

- Sentence: A span with a chain, an operator or two lines, is a shell line when one segment plainly runs a command.
  - Reading A: A chain means an operator or two lines: the words after the comma define "chain".
  - Reading B: Three separate cases: a span with a chain, with an operator, or with two lines.
- Sentence: A handed block that prints the token is refused: `gh auth token` outside the assignment, `gh auth status -t`, `echo $GH_TOKEN`, an `$env:GH_TOKEN` echoed or piped, and `set -x`, a bare `set`, `printenv`, a bare `env` or `export`, `export -p`, `declare -x` or `Get-ChildItem Env:` beside a token set.
  - Reading A: "beside a token set" limits every environment dump from `set -x` to `Get-ChildItem Env:`.
  - Reading B: "beside a token set" limits only the last item or items; the other dumps are refused with or without a token set.
- Sentence: A `str_replace` on `command` is judged on its `new_str`, with one excused edit (the next line).
  - Reading A: "the next line" means the bullet that directly follows, which is about the Stop reply judge and describes no excuse.
  - Reading B: It means the later bullet that begins "A `str_replace` on `command` is excused from the missing-token reason only"; the pointer is probably stale.

## `docs/decisions/agent-end-reap-stops-leftovers.md`

- Sentence: Owner ruling, 2026-12-15 11:05 CST: like time limits in `janitor/sweep.py` do not stay.
  - Reading A: Time limits of the same kind as this one, which are in `janitor/sweep.py`, are removed.
  - Reading B: Just as the time limits in `janitor/sweep.py` do not stay, this batch read gets no time limit either.
- Sentence: Reason: when the 60 s hook cap was in force, a reap that hit it sent no signal and left a server running.
  - Reading A: It is the reason the batch timeout of 2026-10-10 was added in the first place.
  - Reading B: It is the reason the batch timeout no longer exists (it follows the sentence that says so).

## `docs/decisions/agent-model-cap.md`

- Sentence: It goes out as `updatedInput` with no `permissionDecision` when the call is allowed or an override lifts it; a refusal or an ask carries none.
  - Reading A: A refusal or an ask carries no `updatedInput`: nothing is filled.
  - Reading B: A refusal or an ask carries no `permissionDecision`.
- Sentence: Explore stays a Haiku role, so Sonnet is the floor for the judge only. model-row-ok: a quoted sentence
  - Reading A: Only the Agent prompt judge requires Sonnet or higher for an audit Explore; the floor guard does not. model-row-ok: a quoted sentence
  - Reading B: Sonnet is the lowest model only for an Explore that judges (an audit), not for other Explores. model-row-ok: a quoted sentence
- Sentence: `take()` lifts neither, since those refusals pass no spawn model, so `_take_opus` finds no match.
  - Reading A: `take()` lifts neither the Haiku floor refusal nor the held-ceiling refusal. model-row-ok: a quoted sentence
  - Reading B: `take()` lifts neither a refusal under a held haiku nor one under any other held model.
- Sentence: a reply with a `>` block counts as a report when its shape test raises (`_report_since`)
  - Reading A: The reply counts as a report when the report shape test reports a problem with it.
  - Reading B: The reply counts as a report when the shape test function raises an exception.
- Sentence: - Relays. A hold covers only the session he typed in, except a relay whose quote equals one whole record he typed in the sender's chat and sits on an open roadmap step
  - Reading A: The relayed hold is built; the bullet sits under 'Not built:' by mistake.
  - Reading B: The relayed hold is not built, as the 'Not built:' heading says.
- Sentence: An owner override lifts it; it is not one of the role and model guards that only a typed override lifts
  - Reading A: 'It' is the `lane-effort-pin` rule's refusal.
  - Reading B: 'It' is any lane-start rule named just before, including `lane-one-topic`.
- Sentence: Reason: the flag collapses Claude Code's model order onto the variable.
  - Reading A: It explains why `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is not used (the flag is that variable).
  - Reading B: It explains the sentence just before it, about measured rows that date from before the builder pin.

## `docs/decisions/agents-wait-with-monitor.md`

- Sentence: The remedy says to end the turn for the main session's own background command, and names the CI-wake notice that follows `gh pr ready` and `run_in_background`.
  - Reading A: The remedy tells the main session to end its turn when it waits on a background command of its own, because a notice will wake it.
  - Reading B: The remedy tells whoever was refused (such as an agent) to end its turn so that the main session runs the wait as the main session's own background command.

## `docs/decisions/answered-needs-source.md`

- Sentence: A rewrite with no refusal before it stays quiet too.
  - Reading A: A rewrite that some other Stop hook caused, with no refusal from this report check before it, is not checked.
  - Reading B: Any turn marked as a rewrite (`stop_hook_active`) is not checked when no refusal at all can be found before it, for example when the earlier refusal left no trace.
- Sentence: An object follows the word and names no person.
  - Reading A: A condition of the exempt use: an object must follow the word, and that object must not name a person. It applies to both the "I"/"we" form and the "and" form.
  - Reading B: It describes only the example or the "and" form: there, an object follows the word, and nothing names a person.

## `docs/decisions/auto-mode-owner-acts.md`

- Sentence: The guard work re-keys that read.
  - Reading A: Planned guard work, not yet done, will change how a lane's proof reads tags.
  - Reading B: Guard work that exists or is under way already changes that read.
- Sentence: The entry allows a session to merge a pull request that is ready and not a draft, in any repo owned by the swlshiv org (commit 363fdb5bdc, lane drop-old-owner; any pull request: owner, 2026-12-17 13:01 CST): `~/.claude/bin/merge <pr> --confirm --head <sha>`, and `--role lane --step <slug>`.
  - Reading A: `--role lane --step <slug>` are flags that may be added to the merge command.
  - Reading B: `--role lane --step <slug>` is a second, separate allowed form, or is required on every such command.

## `docs/decisions/brief-destructive-git.md`

- Sentence: No subject read: a brief has no tree.
  - Reading A: The check does not read the state of any repo or branch that the command would act on, because a brief has no working tree.
  - Reading B: The check does not read who or what the order is addressed to (the subject of the sentence).

## `docs/decisions/build-dirs-reaped-at-agent-end.md`

- Sentence: A build runs from the worktree root and writes into the folder, so a cwd check on the folder alone deleted live builds (likely risk, 2026-10-27).
  - Reading A: A folder-only cwd check did delete live builds.
  - Reading B: A folder-only cwd check would likely delete live builds; it is a risk that was not seen.

## `docs/decisions/builders-cannot-edit-tests.md`

- Sentence: A statement a parent edited is held only by a result statement of the same exact text, under another def name (the def's name and docstring aside, verdict words unmasked).
  - Reading A: The result statement must have the same text, and it may sit under a def with a different name.
  - Reading B: The result statement counts only when it has the same text and it is under a different def name.
- Sentence: So no other role could commit the merge.
  - Reading A: Without this merge route, no role could commit such a merge, which is why the route exists.
  - Reading B: Because of this route, no role other than the test-author can commit the merge.
- Sentence: Both use the Edit path's predicate (`builder_test_path`, in `hooks/guard.py`).
  - Reading A: The shell redirect/tee/sed/cp reader and the interpreter-script reader both use that predicate.
  - Reading B: The python reader and the node reader both use that predicate.

## `docs/decisions/check-before-add.md`

- Sentence: It lives with decision `search-claim-matches-search`, which holds the tool, the matcher and the send side, and which the owner's 15:03 ruling above also rewrote.
  - Reading A: The refusal (its code and behaviour) is shared with that decision.
  - Reading B: This record sits alongside that decision, as its companion.

## `docs/decisions/checks-share-the-clause-parser.md`

- Sentence: They serve slices B and C, the pre-existing-failure check and the comment narration gloss check, which read the separator, the nearest stop and the clause's place in its sentence.
  - Reading A: Slices B and C are the pre-existing-failure check and the comment narration gloss check.
  - Reading B: The fields serve four things: slice B, slice C and the two named checks.

## `docs/decisions/child-ci-split.md`

- Sentence: It does not turn on CI that starts by hand only.
  - Reading A: A child's CI that is set to start by hand only is not switched to automatic by this ruling.
  - Reading B: The ruling does not add any manual-only CI job to a child.

## `docs/decisions/child-list.md`

- Sentence: The list keeps names only, which works either way.
  - Reading A: Names only is fine whether or not ids may appear in the public repo.
  - Reading B: Names only is fine whichever of the two relays (typed or not) is the valid ruling.

## `docs/decisions/ci-checkout-cut.md`

- Sentence: `checks-2` and `checks-8` keep `fetch-depth: 0` though no reader is known in either half left behind, because the split test wants both halves set up alike; this is a known departure from this rule.
  - Reading A: Neither `checks-2` nor `checks-8` has a known history reader; they keep depth 0 to match their sibling halves.
  - Reading B: `checks-2` and `checks-8` are the halves left after a split, and only those leftover halves lack a reader while their partners have one.
- Sentence: `git archive` of old commits made one fetch each on git 2.43.0; the count on the runner's git is unmeasured.
  - Reading A: Each `git archive` command made one fetch in total.
  - Reading B: Each old commit or old file needed its own fetch.

## `docs/decisions/ci-job-caps.md`

- Sentence: Measured before the cuts: 20.1 median (Dec 23, 2026); 13.5 average over eight runs after the first cut, 11.7 to 15.0 (Dec 24, 2026); 17.3 median and 19.2 slowest over 20 runs from 00:00 CST Dec 25, 2026, with no job waiting for a runner (median 0.2).
  - Reading A: All three figures were measured before the cuts that the next bullets describe (before the second cut).
  - Reading B: Only the 20.1 median is from before the cuts. The other two figures are from after the first cut, so the lead-in 'Measured before the cuts' does not cover them.
- Sentence: Run 52013928023 has all three shard times, 8.8, 12.9 and 14.2 min (14.2 is 1.6 times 8.8), in one run only; no sweep shard led the five runs above, so the rule is not met.
  - Reading A: Only one run has all three shard times recorded, so 'most of five full runs' cannot be met on the imbalance.
  - Reading B: The imbalance above 1.3 times shows in this one run only, not in most of five runs.
- Sentence: At that floor 37 may be 89%.
  - Reading A: A run of 33.0 min would be 89% of a 37 min cap, if 37 was the cap in force.
  - Reading B: The 37 min cap set from these runs may leave the slowest run at 89% or more, over the 80% target.

## `docs/decisions/ci-wait-reads-run-status.md`

- Sentence: The stuck-job judge adds no read until the watched run is `HANG_SECONDS_DEFAULT` old, then at most one jobs read per poll (one request per 100 jobs): the watched run again only when a wake can next be due, one green run per poll while a CI step has no reference (the watched run again once per `HANG_SECONDS_DEFAULT` in that search, and a green run whose read failed after those tried less often), and one PR read for a wake about the entry ahead.
  - Reading A: The one jobs read per poll is either the watched run or one green run; the PR read is extra, outside that limit. A green run whose read failed is tried again only after the runs not yet tried.
  - Reading B: The list after the colon gives separate reads that can add up in one poll. 'A green run whose read failed after those tried less often' may also mean that runs which failed after earlier tries are retried at a lower rate.
- Sentence: That call named a number, or nothing (bare, or a `$var`: the branch then checked out, any branch when none is shown), or a branch (that branch only).
  - Reading A: It lists the three forms the chosen ready call can take, and for each form the branch a push must be on to be tied to that call.
  - Reading B: It states a fact about the one ready call already chosen, or limits the choice of call to these forms, without setting which pushed branches match.
- Sentence: That replaced wait lists no check-in that the open wait, or a draft wait replaced since, also holds for another PR (CI251).
  - Reading A: 'A draft wait replaced since' is a draft wait that was itself replaced later: check-ins it holds for another PR are not listed.
  - Reading B: It is a wait that a draft wait has replaced since (the draft wait did the replacing), so the set of excluded check-ins differs.
- Sentence: When neither names the repo, no read is made, so the ask stays and says the repo is not shown, for a folder in doubt (a variable, a `(`, a reserved word, `|`, `&`, another `||`, `command cd`, `X=1 cd`, `env -C`, `Set-Location`) or a repo flag that does not read (a quoted `-R`).
  - Reading A: The whole rule (no read, ask stays) applies only when the folder is in doubt or the repo flag does not read.
  - Reading B: The rule applies whenever neither source names the repo, and the closing clause only gives the cases where that happens or where the ask says the repo is not shown.

## `docs/decisions/claims-carry-backing.md`

- Sentence: The sentence must also name its check: a backtick span, an MCP tool name, or a word such as returned, returns, refused, refuses, rejected, blocked or said.
  - Reading A: A named check is required only when the sentence passes by a hand-off cite, the case in the sentence just before.
  - Reading B: A named check is required in both passing cases: a failed try of the act in the turn, and a hand-off cite.

## `docs/decisions/copied-lists-fail.md`

- Sentence: Owner, 2026-12-17 08:57 CST: the three typed copies were granted (the hat list, the two step readers, the record-branch name typed as a literal).
  - Reading A: The owner granted the work to remove these three typed copies.
  - Reading B: The owner granted that these three typed copies may stay.
- Sentence: A single value typed twice is read as the Values section says, not a list of fewer than 6 strings.
  - Reading A: A single typed-twice value is read under the Values section, but a list of fewer than 6 strings is not read.
  - Reading B: A single typed-twice value is handled by the Values rules and is not treated as a short list of fewer than 6 strings.

## `docs/decisions/desktop-statusline-mod-limits.md`

- Sentence: `usage-brake` names this mod only as the one reader of `$.session.usage()` (decision `usage-brake`, section "Measured on main").
  - Reading A: The usage-brake decision mentions this mod in one role only: as the reader of the usage call.
  - Reading B: The usage-brake decision names this mod, and no other, as the one reader of the usage call.

## `docs/decisions/draft-until-reviewed.md`

- Sentence: It starts no lint job and no debt retire job only when the draft run of this head is proven; unproven, they run and decide.
  - Reading A: 'It' is only the ready run of a PR that deletes a file under a landed dir (the sentence before).
  - Reading B: 'It' is any ready run on a queued base (the subject of the whole bullet).
- Sentence: Those jobs can delay a macOS job of such a run until a slot frees.
  - Reading A: The draft leg's macOS jobs can delay a macOS job of a daily or manual run.
  - Reading B: The five macOS batch jobs of a daily or manual run can delay a macOS job of a draft run.
- Sentence: Why of the group: a draft run that arrives while a ready PR's run is in progress cancels it, and a pending one is replaced.
  - Reading A: This is what would happen without the draft state in the concurrency group, so it is why the group holds that state.
  - Reading B: This is what happens now, or is the reason for the whole group of draft rules above.

## `docs/decisions/env-file-stays-unread.md`

- Sentence: Such a script may pass its text on when it writes a file, or when its output is substituted, redirected to a file, or piped to more than a filter.
  - Reading A: Only a script with a shell or process call, or one python cannot parse, can pass its text on in these ways.
  - Reading B: Any quoted body run by python or node may pass its text on in these ways, and this defines when a script 'may pass its text on'.

## `docs/decisions/follow-main-checkouts.md`

- Sentence: An `after-main: held ` line of the script, or a checkout that did not move, is `held`; a checkout on another branch is named by it.
  - Reading A: For a checkout on another branch, the held cause names that branch.
  - Reading B: A checkout on another branch is itself named or marked as `held` in the result.

## `docs/decisions/gone-workspace-derived-data.md`

- Sentence: The first component that does not exist is absent.
  - Reading A: The read of the first missing path component must fail as 'not found'. Any other failure keeps the folder.
  - Reading B: It only restates that the first missing component counts as gone, and adds no condition on the kind of error.

## `docs/decisions/grant-reaches-lanes.md`

- Sentence: Moot while `self-edit` gates nothing.
  - Reading A: Only the part of item 4 about `self-edit` reaching the target's agents is moot.
  - Reading B: All of item 4 is moot, including that `merge` does not reach a session's agents.
- Sentence: Superseded, pending ruling 3: the later merge refusal (2026-11-07 13:05 CST) was covered by the "Relayed Merge Yes" entry in settings.json, since removed (ruling `own-eliminate-batch-runner`).
  - Reading A: Item 7 is already superseded, and that stands unless ruling 3 says otherwise.
  - Reading B: Item 7 will be superseded only once ruling 3 is made.

## `docs/decisions/guard-hooks-fail-closed.md`

- Sentence: It fails to the prompt when its script or python is missing, as main does: the owner answers it.
  - Reading A: It behaves as the code on the main branch does: the prompt shows.
  - Reading B: It behaves as a prompt of the main session does: the owner answers it, unlike an agent's prompt, which is refused.

## `docs/decisions/hang-stop.md`

- Sentence: The session's pick on card 1382, not an owner ruling: a tool's window is 1.5 x its own longest quiet stretch in passing runs, else 1.5 x any tool's, else no stop; a stop of a tool with no passing run raises its window 1.5 times.
  - Reading A: With no passing run of its own, a tool's window is 1.5 x the longest quiet stretch of all tools.
  - Reading B: With no passing run of its own, a tool may take 1.5 x the stretch of some other tool (which one is not said).

## `docs/decisions/hold-unsafe-after-round-3.md`

- Sentence: Red CI is split, not a safety hole (owner, 2026-10-15 13:40 CDT).
  - Reading A: A red CI run is a reason to split the change, and is not counted as a safety hole.
  - Reading B: Red CI is its own separate class of finding, apart from safety holes.
- Sentence: After a merge from main, it reads only `git diff origin/main...<head>` for size (item 401 a, owner, 2026-11-08 06:08 CST).
  - Reading A: After a merge from main, the fix check reads that diff only to judge the size of the change.
  - Reading B: After a merge from main, the fix check reads that diff in place of the reviewed-head diff, in order to keep what it reads small.

## `docs/decisions/idle-resume-compacts.md`

- Sentence: It writes the window to the user settings file: the tracked `settings.json` in the pinned checkout (roadmap step c203, /autocompact dirties tracked settings, measured 2026-10-28), a plain file, not a link to the repo, in the cloud (measured 2026-11-02).
  - Reading A: On a computer the user settings file is the tracked `settings.json` in the pinned checkout. In the cloud it is instead a plain file, not a link to the repo.
  - Reading B: The user settings file is the tracked `settings.json` in the pinned checkout, and in the cloud that same checkout file is a plain file, not a link.

## `docs/decisions/install-hooks-whole.md`

- Sentence: A copy install needs it to find `lint/`.
  - Reading A: A copy install needs `override.py` to be able to find `lint/`.
  - Reading B: A copy install needs the `shared_names.install_root` lookup so that `override.py` can find `lint/`.

## `docs/decisions/ios-mac-install-first.md`

- Sentence: Beside it, Degen's work moves to cloud sessions, and the Mac keeps only a holdover (Degen spec `cloud-move`, a draft).
  - Reading A: This is context for the Degen ruling: a likely reason, though the owner gave none.
  - Reading B: This is only a separate fact that holds at the same time, not a reason for the ruling.

## `docs/decisions/janitor-one-machine-wide-sweep.md`

- Sentence: A failed start, process, parent, idle or merged read is named after the holder.
  - Reading A: The output names the failed read after (following) the name of the lock holder.
  - Reading B: The failed read is given the holder's name, so it is reported under that holder's label.

## `docs/decisions/lane-brief-from-step.md`

- Sentence: So the block's own listing can lift a spawn refusal.
  - Reading A: The refusal block's own list of accepted markers, if copied into a brief, satisfies the spawn guard.
  - Reading B: A listing of markers inside the brief's own block (such as the printed brief) satisfies the spawn guard.

## `docs/decisions/lanes-run-no-full-ci-job.md`

- Sentence: The selector follows imports and path reads: a suite is picked for a change to any module that a module it loads imports, or a file it reads by path, and for a change to the suite's own file.
  - Reading A: "a file it reads by path" is a file that the suite itself reads by path.
  - Reading B: "a file it reads by path" is a file that any module the suite loads reads by path.
- Sentence: The CPU wait and the disk floor hold a lint back, and nothing else limits how many run.
  - Reading A: Only the CPU wait and the disk floor limit lints run by `merge --lane-lint` itself.
  - Reading B: Nothing else limits lints at all. This conflicts with the earlier statement that memory over 90% on Linux also refuses a background lint start.
- Sentence: Coordinator pick c, 08:30 CST Nov 12: the hand-off lint runs the mutation test, and the batch-ready lint (a call since removed from the merge tool) runs the hand-off lint only, so it skipped the mutation test.
  - Reading A: The batch-ready lint ran the same checks as a hand-off lint, without the mutation test.
  - Reading B: The batch-ready lint relied on the hand-off lints already run on each lane and ran nothing more of its own.
- Sentence: Still guarding main: after the ready mark CI runs each row whose flag is on, the same set the ready pass now runs, and Rules and records move together, Silent undo check and Code check always run here.
  - Reading A: "here" means the three checks always run in the local ready pass.
  - Reading B: "here" means the three checks always run in CI after the ready mark.
- Sentence: That check adds no ci-job start on a pass (a fail adds one base run per failing check, below): its steps are at most three `bin/verdict` starts, one shell each, inside that run, plus one `git diff` and one GitHub read per `Facts:` claim, which reads unknown when it fails (unmeasured).
  - Reading A: "That check" is the `Rules and records move together` check, described several sentences earlier.
  - Reading B: "That check" is the `--scoped` scope-script read named in the sentence just before.
- Sentence: It still prints what costs seconds: each row that CI or a lane lint already ran, its own row, and the debt-close lint of a head that closes no debt.
  - Reading A: "its own row" is the row of the clash read.
  - Reading B: "its own row" is each already-run row's own line, or some other row of the ready pass itself.
- Sentence: The agent run only moves the readers earlier, so a red from the change's own lines shows before the lane reports.
  - Reading A: "the readers" are the checks, which the agent run runs earlier than the ready pass.
  - Reading B: "the readers" are whoever reads the results, such as reviewers or tools, who see them earlier.

## `docs/decisions/lucidity-design.md`

- Sentence: Session readings, unconfirmed: the By session and By lane orders, the group-head logic and tests built for them on branch `lucidity-page-build` (`groupHead`, `laneShown`, the owner and lane marks), which that branch deletes, the Order select, that Repo stays, and that `concept` comes later.
  - Reading A: The session reads the ruling as also removing the By session and By lane orders, their group-head logic and tests, and the whole Order select. Repo stays and `concept` comes later.
  - Reading B: The branch deletes only the By session and By lane orders with their logic and tests. The Order select stays (with its other options), as does Repo.

## `docs/decisions/machine-load-brake.md`

- Sentence: The by-hand push ended with the grant that repeated it.
  - Reading A: The practice of pushing by hand stopped when a later grant, which restated that ruling, was made.
  - Reading B: The practice of pushing by hand stopped when the grant that had restated the ruling itself ended.
- Sentence: The lift is handed on, so a run lifted in its first wait still takes its slot more than 10 minutes later.
  - Reading A: An override given in the first wait still applies at the slot take, even when the take comes more than 10 minutes later.
  - Reading B: A run lifted in its first wait gets its slot only after a further 10 minutes or more.
- Sentence: It cannot stop a process it started; the owner's override or a session that goes on does that.
  - Reading A: The held started session cannot stop its own process; the override or an unheld session can.
  - Reading B: The brake cannot stop a process that the held session started; only the override or an unheld session does that.
- Sentence: The offer line for this rule reads "refusal or hold": a refusal reason never names the CPU or says wait, so the word is neither (`override.offer`).
  - Reading A: A refusal reason has neither mark (CPU or wait), so the offer cannot tell which case it is and uses the general words "refusal or hold".
  - Reading B: The offer uses a word that is neither "CPU" nor "wait", so that the offer line is not mistaken for a refusal reason.

## `docs/decisions/main-branch-protection.md`

- Sentence: The preview and set below write the removed one-check form, which does not apply to this repo: do not run `--confirm` for it.
  - Reading A: The one-check form is not for this repo, so do not run `--confirm` for this repo.
  - Reading B: The removal of the one check does not apply to this repo (it keeps its check), and the commands write a form that was removed elsewhere, so do not run `--confirm`.
- Sentence: The owner chose c over the ruling that a repo changes to fit a shared tool, never the tool to fit a repo.
  - Reading A: The owner chose c even though it goes against that ruling (an exception to it).
  - Reading B: The owner preferred option c to another option that was based on that ruling.
- Sentence: Queue form, `protect.py --queue`: one ruleset of its own, holding only the `merge_queue` rule, with the queue settings of ruleset 29362865 (`QUEUE_PARAMS`), and the required `all-jobs-passed` check pinned to app id 15368, as that ruleset pins it.
  - Reading A: The ruleset holds two things and no more: the `merge_queue` rule and the required `all-jobs-passed` check.
  - Reading B: The ruleset holds only the `merge_queue` rule, and the required check is set somewhere outside that ruleset.

## `docs/decisions/merge-confirm-repo.md`

- Sentence: A lane names its own step, so the branch alone would prove `main`.
  - Reading A: Because a lane chooses its step, a check of the checkout's branch alone would let a lane pass from a checkout on `main`, so the head-branch check is also needed.
  - Reading B: Because a lane names its own step, the branch name by itself is treated as enough proof, including for `main`.

## `docs/decisions/merge-lock.md`

- Sentence: `confirm` also calls it before each undo check (3600 s, `UNDO_CHECK_LOCK_SECONDS`), before the claim and again inside the fresh-base proof.
  - Reading A: The undo checks are the one before the claim and the one inside the fresh-base proof, and `confirm` extends before each of those two.
  - Reading B: `confirm` extends before each undo check, and also separately before the claim and again inside the fresh-base proof.
- Sentence: On `GitLock` the released-commit push fails too.
  - Reading A: On `GitLock`, a failed push of the released commit is also reported as Unlock failed.
  - Reading B: On `GitLock`, when the delete fails, the released-commit push also fails as a result.

## `docs/decisions/merge-needs-current-base.md`

- Sentence: It is not the 360-minute check timeout above.
  - Reading A: The 500-job capacity (and the old 360 capacity) is not the same number as the 360-minute check timeout.
  - Reading B: The build limit of 6 set by this ruling is not the setting of the 360-minute check timeout, which it leaves unchanged.
- Sentence: Either way `replace(old, new, 1)` then changes the first match, which may be the wrong spot.
  - Reading A: (This sentence is in mutant-anchor-census.md.) In both mutation runs, an anchor that the run does not stop on makes `replace` change the first match.
  - Reading B: Whether the anchor is stale or ambiguous, `replace` changes the first match.

## `docs/decisions/merge-practices.md`

- Sentence: A PR GitHub reads BLOCKED under "none" or "first-proof" refuses and names the branch protection and requiredChecks; under a list it refuses when the green head is blocked for another cause.
  - Reading A: Under a list, it refuses when the head is blocked for a cause other than the listed checks.
  - Reading B: Under a list, it refuses when the head is blocked for a cause other than the branch protection and requiredChecks.

## `docs/decisions/merge-reinstalls-from-main.md`

- Sentence: After a `cd` into the pin, other commands that change files (such as `dd`, `touch`, `rsync`, `perl -pi`, `sort -o`, `unlink` and inline `python3 -c`) still pass on files outside the names an override opens, such as CLAUDE.md and `bin/merge`.
  - Reading A: CLAUDE.md and `bin/merge` are names an override opens, and these commands pass on all other files.
  - Reading B: CLAUDE.md and `bin/merge` are examples of files outside the override names, on which these commands pass.

## `docs/decisions/merge-union-reads-lost.md`

- Sentence: Both parents added entries to one statement that holds no test case, a case tuple in a function or a module-level table.
  - Reading A: The statement is not a test case; it is a case tuple inside a function, or a module-level table.
  - Reading B: The statement holds no test case and no case tuple (in a function or a module-level table).
- Sentence: A display is a union when the result holds each entry as often as the parent that holds it most, and no more often than both parents added it beyond the base (`_entry_union`).
  - Reading A: The result's count of an entry is at least the larger parent count and at most the base count plus what both parents added.
  - Reading B: The result's count of an entry is at least the larger parent count and at most the number of times both parents added it, with the base count not included.

## `docs/decisions/mods-deferred-table.md`

- Sentence: It adds files touched per agent.
  - Reading A: The mod adds a view of the files each agent touched.
  - Reading B: Using the mod makes each agent touch more files.

## `docs/decisions/mutants-one-file-per-rule.md`

- Sentence: The file is parsed and never run, so a row joins no name or call.
  - Reading A: A row can hold only literals: it cannot use a variable name or a function call.
  - Reading B: Loading a row file adds no name and makes no call in the program that loads it.

## `docs/decisions/no-merge-onto-red-main.md`

- Sentence: a cancelled run with no red job, unless the cross-group clear below clears it, or it is superseded and no older run of its group stands in for it (the judged rule below);
  - Reading A: A superseded cancelled run with no older run to stand in is a case that is UNKNOWN.
  - Reading B: Both parts after "unless" are exceptions, so such a superseded run is not UNKNOWN. The judged rule below says it is UNKNOWN.
- Sentence: A run with a red job and a re-run in flight get no remedy. It is never swapped for an older run: on the base, `judge_runs`'s twin rule would reach across commits.
  - Reading A: Two kinds of run get no remedy (one with a red job, one being re-run), and "It" is the re-run in flight.
  - Reading B: One run that has both a red job and a re-run in flight gets no remedy, or "It" is any run that gets no remedy.
- Sentence: The one home of the judge is `judge` in `actions/ci-alarm/clear_rule.py`, which `base_state` in `merge/merge_host.py` calls; the CI alarm reads the same file for its clear rules, not `judge`.
  - Reading A: The CI alarm does not use `judge` at all.
  - Reading B: The CI alarm does not use `judge` for the whole verdict, but still calls it through `clear_rule.py --judge` for cross-group clears, as the cleared-run bullet says.
- Sentence: A revert line of a later commit of that push counts, when the commit it reverts is neither that commit nor one after it.
  - Reading A: "That commit" is the commit being read: the reverted commit must be earlier than it.
  - Reading B: "That commit" is the later commit that holds the revert line: the reverted commit must be earlier than that one.

## `docs/decisions/notes-merge-union.md`

- Sentence: An edit in place does not keep a revived note.
  - Reading A: Editing a revived note in place does not let it pass: it is still refused.
  - Reading B: An edit of an existing note in place is not counted as a revived copy.
- Sentence: That measurement dates this record: a change in how GitHub handles `merge=union` would date it again.
  - Reading A: The record depends on that measurement, so a change in GitHub would make the record out of date.
  - Reading B: The measurement gives the record its date, and a new change would give it a new date.

## `docs/decisions/open-work-to-roadmap.md`

- Sentence: It answers waiting-page item 989 (the owner's question on solved gripes whose cause was a non-compliant repo), pick a: "such findings become repo notes and the gripes decisions sheet is archived".
  - Reading A: "It" is the 21:46 CST Dec 5 ruling.
  - Reading B: "It" is another of the rulings above, such as the 18:16 CST option.
- Sentence: Sim Manager's reading of 18:16, file not named by owner: every gripes file on the ledger, the open gripes.
  - Reading A: The scope is every gripes file on the ledger, and "the open gripes" says that only the open gripes in them are covered.
  - Reading B: The scope is every gripes file on the ledger, and also the open gripes (or a part of the sentence is missing).

## `docs/decisions/opus-grant-expires.md`

- Sentence: The grant is for several lanes in a row, and it needs a fresh session: a running session keeps the old value.
  - Reading A: The grant that raises the fallback is the route to use for several lanes in a row (one lane passes the model on the call instead).
  - Reading B: Each owner grant covers several lanes in a row.

## `docs/decisions/outsider-fixed-numbers.md`

- Sentence: Ruling 107a answers its question in form.
  - Reading A: The ruling gives the means to answer the note's question, but no data answers it yet.
  - Reading B: The ruling formally counts as the answer to the question.

## `docs/decisions/owner-feedback-inbox.md`

- Sentence: The label adds no line, so a note is a burst by the Burst bullet's own test.
  - Reading A: A note is judged a burst or not by the Burst test on the note's own lines.
  - Reading B: Every saved note counts as a burst.

## `docs/decisions/owner-override.md`

- Sentence: It lifts that rule's settings write and the no-model refusal of `agent-role-model` only when he typed it (Outside every override).
  - Reading A: "that rule" is `agent-model-cap`, whose settings write is meant (the section "Only a typed override" supports this).
  - Reading B: "that rule" is `agent-role-model`, the rule named last before it.
- Sentence: Limit: a frame that lost its own closing tag, with one in its body or in a later frame's, reads as a closed frame and then the owner's words, and so does a frame that opens inside a line; as the first thing in a prompt it grants nothing.
  - Reading A: Either kind of frame, when it is the first thing in a prompt, grants nothing.
  - Reading B: Only the last-named case ("it"), or only the lost-closing-tag case, grants nothing when it is first.

## `docs/decisions/page-ask-sheet-bar.md`

- Sentence: The 40% limit holds elsewhere. There the ask receipt's first line stays whole, the newest send receipt still shows, and its Undo can be cut.
  - Reading A: "There" means screens 500px high or less, where the bar keeps its floor.
  - Reading B: "There" means "elsewhere", the screens where the 40% limit holds.

## `docs/decisions/page-call-one-form.md`

- Sentence: The slug decides, not the server's name, so another server's `db_write` is never one.
  - Reading A: Another server's `db_write` with no `slug` is never a page database call.
  - Reading B: No other server's `db_write` is ever a page database call, even with a `slug` (this conflicts with the sentence before it).
- Sentence: It reads the rewrite after a refusal too, and a session that only peers write to.
  - Reading A: The Stop check reads the rewrite even after a refusal, and it also runs in a session that only receives peer messages.
  - Reading B: The Stop check reads the rewrite after a refusal, and also reads a rewrite made by a session that only peers can write to.

## `docs/decisions/page-moves-off-claude-artifacts.md`

- Sentence: Through captured undo mail it can delete a stored answer or ask, delete the receipt of an answer it deletes, and restore a record it wrote.
  - Reading A: The leaked key can put back any record content that it writes itself in the mail's `prior`.
  - Reading B: The leaked key can restore only a record that was written earlier with that key.
- Sentence: The first two are owner-ruled checks and need the owner's grant before they go.
  - Reading A: The first two are the first two entries of the Departs from list: `export_check` and the page-built stamp with the stale-publish guard.
  - Reading B: The first two are two items of a retired list that the sentence no longer shows before it, so they may be other things, such as `export_check` and `export_page.py`.
- Sentence: That forges grants.
  - Reading A: The answer mail that a leaked key writes can forge grants.
  - Reading B: All the listed writes, the file adds and removes included, can forge grants.

## `docs/decisions/page-stale-publish.md`

- Sentence: No file written but the hang stop's temp files (the read of main's page too), no timer, no process left running (`test_stale_pages.py` proves the call counts).
  - Reading A: The read of main's page also writes no file except the temp files of a hang stop.
  - Reading B: The read of main's page is one more source of the hang stop's temp files, or is also covered by the no-timer and no-process claims.

## `docs/decisions/pick-cites-ruling-before-send.md`

- Sentence: A mailbox default was held against an owner page item and a plan rule.
  - Reading A: A coordinator kept to a mailbox default that went against an owner page item and a plan rule.
  - Reading B: A mailbox default was put on hold, or objected to, because of an owner page item and a plan rule.

## `docs/decisions/plan-needs-refuter.md`

- Sentence: with no such line, the first word in the report's first paragraph (up to its first blank line).
  - Reading A: The reader takes the first verdict word (`holds`, `revise` or `refuted`) found anywhere in the first paragraph.
  - Reading B: The reader takes only the very first word of the first paragraph.
- Sentence: A run with one finish that gives a word is judged on date and word at each finish.
  - Reading A: A run with at least one finish that gives a word is judged on date and word against each of its finishes.
  - Reading B: A run with exactly one finish that gives a word is the case meant, and a run with several such finishes is judged some other way.

## `docs/decisions/plan-refuter.md`

- Sentence: A clash, a `revise` or `refuted` verdict the orchestrator does not take, goes to the orchestrator first.
  - Reading A: A clash is a `revise` or `refuted` verdict that the orchestrator rejects. The orchestrator settles it first, before any question to the owner.
  - Reading B: A clash is a verdict that someone else, such as the planner, raised and that must first be sent to the orchestrator, because the one who did not take it is not the orchestrator.

## `docs/decisions/pr-ledger.md`

- Sentence: A run's jobs are read only when that run did not succeed, plus, for each candidate run it examines, its jobs and, unless the red already stands, its workflow file.
  - Reading A: Jobs are read for each run that did not succeed. In addition, each candidate run that is examined has its jobs read (even if it succeeded), and its workflow file unless the red already stands.
  - Reading B: Jobs are read only for runs that did not succeed, and for each of those candidate runs the workflow file is also read unless the red already stands.
- Sentence: The reads are bulk reads, so a budget under a tenth stops the run.
  - Reading A: The run stops when less than a tenth of the GitHub API rate limit remains.
  - Reading B: The run stops when the budget allowed to these reads is under a tenth of some other total that the sentence does not name.

## `docs/decisions/pr-review-record.md`

- Sentence: Unknown: what banchi names.
  - Reading A: It is unknown which pull request the number #1002 names in the banchi repo.
  - Reading B: It is unknown what the word banchi refers to.
- Sentence: It uses an ordinary merge commit.
  - Reading A: The lane uses an ordinary merge commit when it merges origin/main into its branch.
  - Reading B: The PR merges into main with an ordinary merge commit.
- Sentence: The 2026-12-06 21:08 CST ruling removed the guard path check (it replaced the 2026-10-15 path list).
  - Reading A: The removed guard path check had earlier replaced the 2026-10-15 path list.
  - Reading B: The 2026-12-06 ruling replaced the 2026-10-15 path list.
- Sentence: `standing_refusal` (a standing role's `--confirm`, and a lane's `--confirm` on a pull request whose head is not its step's lane branch) and `release_check` (run before a batch join) refuse on one.
  - Reading A: They refuse because of what a review log on the pull request says or lacks.
  - Reading B: They refuse whenever a review log is present on the pull request.
- Sentence: It drops the review-log push check that he granted at 16:27 CST Dec 13 in the coordinator-role chat, and the one step `handed-in-push-needs-record` named.
  - Reading A: The ruling drops the granted check and also drops the single roadmap step that was named `handed-in-push-needs-record`.
  - Reading B: The ruling drops the check he granted, plus the one step that the item `handed-in-push-needs-record` had named.

## `docs/decisions/precompact-handoff.md`

- Sentence: Claude Code compacts at the second term and starts an early summary at the first; the hook takes the lower, since what an early summary keeps is not read.
  - Reading A: Messages that come after the early summary starts, and that the compaction keeps, are never read into a summary, so the checkpoint must fire before the early summary.
  - Reading B: The hook (or the session) never reads the text of the early summary itself, so the checkpoint must fire before it.
- Sentence: Its goal was no time cap.
  - Reading A: The goal of removing the 20-minute cap was to have no time cap at all.
  - Reading B: The 20-minute cap was meant not to act as a real time cap.
- Sentence: **An audit before the compaction, with a script's list of what came after:** 22 of the 41 missing things.
  - Reading A: That method found only 22 of the 41 missing things.
  - Reading B: That method still missed 22 of the 41 things.
- Sentence: Not caught: an open PR that this session did not open in its own transcript (an agent's create, a `gh api` create whose output gives no number or an unsure count, one inside `$(...)`, one whose output holds no URL when its route holds a variable, when it names `{owner}/{repo}` after a move to another folder, or when a call in the same output failed, one whose number stands after other words on its line, or before them with no `#`, a create after `/clear` or a fork, a create that ran in the background, a PR the merge tool opened, a create in a call that ended in error; `case_api_create_forms` in `hooks/test_handoff_wave2.py` holds the `gh api` forms) and that the audit does not list as MISSING, or a check-in or question that the audit does not list as MISSING with a backticked token.
  - Reading A: 'when its route holds a variable', 'when it names {owner}/{repo} after a move' and 'when a call in the same output failed' are three conditions on a create whose output holds no URL.
  - Reading B: Some of these (for example 'when a call in the same output failed') are separate cases of a missed create that do not require the output to hold no URL.

## `docs/decisions/public-paths-no-scrub.md`

- Sentence: Its Known limits name the gaps.
  - Reading A: The Known limits section of decision `waiting-data-in-repo` names the gaps of the export scan.
  - Reading B: The Known limits section of this record names the gaps.

## `docs/decisions/push-skip-on-proven-tree.md`

- Sentence: `bin/ci-job` and lane lint read the same output as `all` and make no pick of their own.
  - Reading A: They treat that output as if it said `all`, so they run every suite.
  - Reading B: They read the same output that `all` comes from, and follow whatever it lists.
- Sentence: A diff whose every changed path is under `docs/` gets no added flag, a failed picker included, so its flags are the hand rows'
  - Reading A: On a docs-only diff, even a failed picker adds no flag. This is an exception to the later sentence that a picker that fails turns every flag on.
  - Reading B: Only the added (derived) flags are withheld. A failed picker still turns every flag on, as the later sentence says.
- Sentence: owner item 857 b (2026-11-15 19:48 CST, "Overrule: the ruling reopens") held it in full.
  - Reading A: Item 857 b upheld the records-only skip ruling in full.
  - Reading B: Item 857 b put the ruling on hold, or reopened it, in full.

## `docs/decisions/question-form.md`

- Sentence: Both get the eight items of its prompt (decision `question-reviewer-agent-hook`)
  - Reading A: The chat box and the page write both get the eight items of the judge prompt.
  - Reading B: `old_str` and `new_str`, or the code guard and the model, named in the sentences just before, both get them.

## `docs/decisions/question-reviewer-agent-hook.md`

- Sentence: The spawn check of the same hook fails open and takes the same time.
  - Reading A: The spawn check gets the same time cap as the question call.
  - Reading B: The spawn check runs for as long as the question call does.

## `docs/decisions/questions-go-to-owner.md`

- Sentence: The form check refuses no other line: `form_problem` and the past-ruling check judge the Goal, Problem, Based on, Departs from and Unvetted lines.
  - Reading A: The form check refuses nothing for any extra line in the reply; other checks judge the named lines.
  - Reading B: The form check refuses only the lines just described, and the named lines are the only other lines that any check can refuse.
- Sentence: Coordinator pick a, 2026-11-21 06:27 CST, taken under the past-ruling guard's cite of owner ruling own-goal-dont-wait-on-me, 20:18 CST Nov 14: do not wait on the owner for an act that can be undone.
  - Reading A: The coordinator's pick a is the rule in the sentence before it (a send on a `session_inactive` failure counts).
  - Reading B: The coordinator's pick a is the general ruling itself: do not wait on the owner for an act that can be undone.
- Sentence: A rotation updates it.
  - Reading A: A rotation updates the `page-writer` key.
  - Reading B: A rotation updates the writer named in `meta/page`.

## `docs/decisions/readonly-agent-moves-no-checkout.md`

- Sentence: It reads the verb's own folder (a leading `cd`, or `git -C <path>`), a `bash -c` or `ssh` text, and each `$( )` text, in Bash and PowerShell.
  - Reading A: "It" is rule `readonly-shell-write`.
  - Reading B: "It" is `session-home` and `other-checkout`, named in the sentence before.

## `docs/decisions/ready-mcp-mark-guard.md`

- Sentence: Any other mark gets its head read here, once per selector, after the agent scan, when a pass stood.
  - Reading A: Any mark that the rule can judge, other than the unjudged cases in the sentences before, gets a head read.
  - Reading B: Any mark other than an MCP update, such as the shell mark, gets its head read by this rule.

## `docs/decisions/recovery-independent-of-state.md`

- Sentence: Exit 1 (local `main` holds a commit that `origin/main` lacks), exit 128 (no local `main` or no `origin/main`) and a read that did not run keep main's verdict, the refusal.
  - Reading A: The verdict is the one the code on branch main already gave: refuse.
  - Reading B: The verdict is the one for a move that involves the `main` branch: refuse.
- Sentence: Reason: a guard on the recovered state is silent on the day of loss.
  - Reading A: A recovery control that depends on the state it recovers does not work when that state is lost.
  - Reading B: A check that watches the recovered state reports nothing when that state is lost.

## `docs/decisions/restated-text-follows-home.md`

- Sentence: The debug log says Claude Code does not load a CLAUDE.md from a session scratchpad (debug3.txt, lines 45 and 169), so the retire case cannot run from one (debt `probe-runner-cannot-force-model`).
  - Reading A: The probe case that would justify deleting (retiring) the line from the agent files cannot run from a scratchpad folder.
  - Reading B: A separate test case named 'retire' in a probe runner cannot run from a scratchpad folder.

## `docs/decisions/run-cancel.md`

- Sentence: Departs from the ask, which named two reads. A single list of unfinished runs needs a lookback window, a number the repo would pick to decide which runs get cancelled (decision `time-limits-end-hangs-only`).
  - Reading A: The tool makes more reads than the two asked for (one per status), because one list of all runs would need a lookback window.
  - Reading B: The ask's two-read design is the single list of unfinished runs, and it was rejected because it would need a lookback window.

## `docs/decisions/scratchpad-owner.md`

- Sentence: On main it is refused. Here it is allowed for this session's own repo only.
  - Reading A: Before this change (the code on the main branch) the act was refused; with this change it is allowed for this session's own repo.
  - Reading B: A main (top-level) session is refused, and the case described 'here' is allowed; after merge the sentence can also read as if the current main branch still refuses it.

## `docs/decisions/search-claim-matches-search.md`

- Sentence: The tool's three printed hits refuse a none of the same words.
  - Reading A: When item-search prints hits (in the incident or example, three) for some words, the guard refuses a none claim for those words.
  - Reading B: There are three specific kinds or instances of printed hit, defined elsewhere, that each block a none claim for the same words.
- Sentence: Freshness stays this session.
  - Reading A: A search counts as backing if it ran at any time in this session.
  - Reading B: Only searches of the session itself count for freshness, and this rule about item-search calls does not change the existing freshness rule.

## `docs/decisions/session-board-mod-limits.md`

- Sentence: Reason: each record is small.
  - Reading A: Small records are why the mod can give one view of all sessions with no typed "status?".
  - Reading B: This explains the title or a privacy choice: the records are kept small because they hold only names and counts.
- Sentence: Why: Oct 26, a UI session waited on a question box while its background agents filled the disk and crashed it.
  - Reading A: The agents crashed the UI session.
  - Reading B: The agents crashed the disk or the computer.

## `docs/decisions/session-messages.md`

- Sentence: The line alone gives the address.
  - Reading A: The address is read only from the `sent` line, never from the command.
  - Reading B: The `sent` line by itself is enough to give the address, with no other read.
- Sentence: Such a reply starts no new turn only at a `mail wait` notice whose turn-start listing shows the reply and no new request.
  - Reading A: The only case in which such a reply does not start a new turn (for the duty check) is a `mail wait` notice whose listing shows the reply and no new request.
  - Reading B: At a `mail wait` notice, such a reply fails to start a new turn only there, and the rule for other kinds of prompt is left unstated.
- Sentence: A local session's address is found by its id under every repo of this computer, so a session idle in a folder with no repo still hears, and it adds the shared repo address.
  - Reading A: Every local session also adds the shared repo address of the repo where its address was found.
  - Reading B: The session idle in a folder with no repo also adds a shared repo address.
- Sentence: The proxy served the store only after `add_repo` for the measuring session; such a session needs the repo attached by that account's Claude GitHub connection.
  - Reading A: A cloud session under ssemwal-cdc needs the repo attached through that account's connection.
  - Reading B: Any session like the measuring one needs the repo attached through its own account's connection.

## `docs/decisions/session-tiers.md`

- Sentence: when the lock is taken, the holder may be an agent that makes a change on the roadmap branch, above all in a repo with one lane that uses agents and no coordinator, triage, consultant or batch runner setup.
  - Reading A: The one who takes the lock may itself be an agent, which then changes the roadmap branch.
  - Reading B: Once a session holds the lock, that holder's agent may make changes on the roadmap branch.
- Sentence: Not built: taking out any PR.
  - Reading A: The tool cannot take out a PR that is not past the window; only PRs past the window can be taken out.
  - Reading B: Some wider take-out (any PR, for any reason or by any session) is planned and missing.
- Sentence: A lane the owner started merges its own lone lane only under that repo's merge grant or the owner's named act (owner, 2026-11-02 15:14 CST).
  - Reading A: The lane merges its own pull request, when it is a single unbatched lane, only under the grant or named act.
  - Reading B: Only an owner-started lane that is the sole lane in the repo (no other lanes) merges itself under this condition.
- Sentence: Never a lane directly.
  - Reading A: The owner does not bring anything new to a lane directly; it goes to the coordinator's chat.
  - Reading B: The coordinator never routes an item straight to a lane (it goes through triage or a new session).

## `docs/decisions/shared-resource-owner.md`

- Sentence: A change to the preflight or the holds goes to the owner as a hand-off, never an override.
  - Reading A: "The owner" is the owning repo of the shared machine, so the change is handed off to that repo.
  - Reading B: "The owner" is the person (Shivam), so the change is handed to him.

## `docs/decisions/shared-savings-every-surface.md`

- Sentence: The refuter found `citation_problem` reads only `path::name` and that the `past_rulings` index is filtered open entries only, so a valid id can fail it.
  - Reading A: The index is filtered to hold open entries only.
  - Reading B: The index has open entries filtered out, or is filtered only for open entries, so some other set of entries is missing.

## `docs/decisions/shared-savings-mandate.md`

- Sentence: It starts after step R28, step 3.
  - Reading A: Step R29 starts after step 3 of step R28.
  - Reading B: Step R29 starts after step R28, and "step 3" is R29's or R28's place in an order.
- Sentence: No plan or refuter read exists for R1, parts 1-2, themselves.
  - Reading A: "R1" is a ruling or request label (like R2) whose parts 1-2 have no plan or refuter read.
  - Reading B: "R1" is a slip for step R29, whose parts 1-2 are granted.

## `docs/decisions/silent-undo-check-design.md`

- Sentence: A bare path excuses nothing, and no reason excuses nothing.
  - Reading A: A missing or empty reason excuses nothing.
  - Reading B: No kind of reason is without effect, or a reason with no path excuses nothing.
- Sentence: A same-call commit that the guard cannot read is left unjudged alone, and never refused.
  - Reading A: Only that commit goes unjudged; the rest of the push is still judged.
  - Reading B: The guard leaves that commit alone: it is not judged and not refused, with no statement about the rest of the push.

## `docs/decisions/sim-test-is-the-one-boot-path.md`

- Sentence: A CMD that ends sooner leaves what it started running.
  - Reading A: A CMD that ends within the 9 s after a stop leaves the processes it started still running, because only a CMD that is still running then is killed with its tree.
  - Reading B: Any CMD that ends before a hang stop or other stop, including on its own, leaves the processes it started still running.
- Sentence: A process that forks after the TERM's read, and has lost its parent before the KILL's read, is missed by both.
  - Reading A: A process that is created (forked) after the TERM's read, and is orphaned before the KILL's read, is missed by both reads.
  - Reading B: A process that itself forks a child after the TERM's read, and has itself lost its parent before the KILL's read, is missed by both reads.

## `docs/decisions/spawn-searches-existing-builds.md`

- Sentence: A call without `--prior-work` keeps through `tail -N` only.
  - Reading A: A search call without `--prior-work` still counts as a search only when its pipe is `tail -N`.
  - Reading B: A call without `--prior-work` keeps its output lines for the reader only through `tail -N`, with no statement on whether it backs a line.

## `docs/decisions/spawns-use-no-window.md`

- Sentence: On other platforms it adds nothing there.
  - Reading A: On other platforms the wrapper adds no creationflags, but may still replace stdin.
  - Reading B: On other platforms the wrapper changes nothing: no flag and no stdin replacement.

## `docs/decisions/stale-cites-at-merge.md`

- Sentence: A repo that is not shallow never runs `git fetch --unshallow`, and the lock and snapshot reasons never deepen.
  - Reading A: When the base read is unknown because of a lock or a snapshot problem, the step does not deepen the clone.
  - Reading B: Some other 'lock' and 'snapshot' reason codes of the step, not defined in this record, never trigger a deepen.
- Sentence: A lower-case `stale-cites: unknown, ...` line for untracked Markdown, which only part of the range read, keeps the exit as it was.
  - Reading A: The unknown line is about untracked Markdown that only part of the range check reads, and it does not change the exit code.
  - Reading B: The unknown line is about Markdown that the range check read only in part (for example not tracked at head), and it does not change the exit code.

## `docs/decisions/stall-watch.md`

- Sentence: The table lists the same processes.
  - Reading A: The process table shows the same set of processes that the STALL report lists for a job with no child (its own pid).
  - Reading B: A table elsewhere (for example the process table that the CPU or Stop check reads) lists the same processes as the STALL line in general.
- Sentence: A job that sends that line to a log it names is still writing, so it is no stall (owner ruling, 2026-10-26: the watcher reads named logs, in place of the rule that it does not change).
  - Reading A: The ruling that the watcher reads named logs replaces an earlier rule that the watcher is not to be changed.
  - Reading B: The watcher reads named logs as a substitute for a rule that says a named log does not change (or that "it", the job, does not change).

## `docs/decisions/stalled-steps.md`

- Sentence: The build also still holds a parked read of old session tags (skill `roadmap`).
  - Reading A: The build still has code that reads old session tags, but that code is set aside and does not run.
  - Reading B: The build still reads old session tags, and those tags belong to parked (paused) work.
- Sentence: Owed, not built: the line's refusal, a caller for the close and the backlog pass, above.
  - Reading A: Three things are owed: the refusal, a caller for the close, and the backlog pass.
  - Reading B: Two things are owed: the refusal, and one caller that runs both the close and the backlog pass.

## `docs/decisions/standing-merge-grant.md`

- Sentence: It lifts no merge check and covers no check-lifting flag.
  - Reading A: "It" is the standing merge grant.
  - Reading B: "It" is the auto-mode entry "Lane Own Merge" (or the act in the sentence before: marking ready and taking out).
- Sentence: The lock ref POST carries the check.
  - Reading A: The lock ref POST also has its own check before any resend, like the merge PUT.
  - Reading B: The POST itself is the check, because creating the ref fails when the ref already exists.
- Sentence: Any other write with no check is sent once, and its check is a new step.
  - Reading A: Adding a check for such a write is new work that needs its own roadmap step.
  - Reading B: After the one send, the check of whether it landed is done as a separate later step of the run.

## `docs/decisions/stop-guardrail-is-command-hook.md`

- Sentence: Silently changed, weakened, removed, or reversed with no visible approval is FLAG.
  - Reading A: "With no visible approval" applies to all four: a change, weakening, removal or reversal with no visible approval is FLAG.
  - Reading B: A silent change, any weakening or any removal is FLAG, and "with no visible approval" limits only reversals.

## `docs/decisions/strict-run.md`

- Sentence: Leaves `no test on merge` out, in one line, while a private repo has `requiredChecks` "none" and no workflow has a `pull_request` trigger: `ci` already gives that wait as a known gap.
  - Reading A: The command omits the item and prints one line that says it left it out.
  - Reading B: The item is left out of one particular line of the output.
- Sentence: The scorecard never counts.
  - Reading A: A change to the scorecard file never makes a reading stale.
  - Reading B: The scorecard group itself is never counted in the strict verdict.
- Sentence: a lane that adds a group (`fixed-wait`, `secrets`, `scripts`, `markers`, `map`) leaves that step green.
  - Reading A: A requirement: a lane that adds a group must leave the step green.
  - Reading B: A claim: adding one of these groups does not turn the step red.

## `docs/decisions/test-practices.md`

- Sentence: Every `sleep` that lint/find_time_pinned.py lists counts, a stand-in's included, unless its own line carries `time-pinned-ok: <reason>`.
  - Reading A: Each listed sleep counts as a forbidden fixed sleep.
  - Reading B: Each listed sleep counts in the lint's tally of findings.

## `docs/decisions/test-spot-check.md`

- Sentence: A plant wears the frame of a real target of its pack (that target's group and marker, its number of neighbours, its place in the class run, and, where the target or its first neighbour is shown above, a text an earlier plant lists).
  - Reading A: Where the real target or its first neighbour is marked (shown above), the plant reuses a text that an earlier plant listed, so it shows the same mark.
  - Reading B: The frame includes some text that an earlier plant already lists, placed above the plant only when the real target's text is above it.

## `docs/decisions/test-temp-standard.md`

- Sentence: Each repo keeps its own helper (Degen Swift: `TempDirSupport.swift`), and this repo does not check its ages.
  - Reading A: This repo does not check the age limits that another repo's helper uses to sweep old run folders.
  - Reading B: This repo does not check how old the other repo's helper or its run folders are.

## `docs/decisions/time-limits-end-hangs-only.md`

- Sentence: The 16:34 sentence that his words name is under Rulings.
  - Reading A: The 16:34 sentence that the two roadmap steps call his words is quoted under Rulings.
  - Reading B: The sentence that his own words refer to (something he named) is under Rulings.

## `docs/decisions/uniform-over-variants.md`

- Sentence: The third sentence, the names-only bound, is the consultant's reading (2026-11-24 19:50 CST), not the owner's words.
  - Reading A: It means the sentence that starts "Also never flag a change that names only swlshiv/claude-settings", which is the fourth sentence of the bullet, so the ordinal is wrong or counts from another start.
  - Reading B: It means the literal third sentence, "Never flag a change to the shared tool that every repo gets alike", although that sentence holds no names-only bound.

## `docs/decisions/ux-house-rules.md`

- Sentence: A script that counts the writes was weighed and dropped, because it reads the line that sends and not the press that waits: on banchi's Review, the line is in use and a busy flag still drops the next press (refuter, 2026-12-27).
  - Reading A: "Line" is the queue of saves: the script would see that a save queue is used, but not that a press still waits or is dropped.
  - Reading B: "The line that sends" is the line of code that sends the write, which the script reads instead of the press handling.
- Sentence: A lane checks `ux-swift-same-intent` (L), roadmap step ux-swift-same-intent-check.
  - Reading A: A lane is assigned to examine whether to adopt `ux-swift-same-intent`, and the question is still open.
  - Reading B: The rule `ux-swift-same-intent` is enforced by a lane's check instead of being a house rule entry.

## `docs/decisions/waiting-data-in-repo.md`

- Sentence: It refuses a token, a key, a cookie or auth header, a named cookie set with `=`, a bare bearer or basic credential, a password or credentials in a URL.
  - Reading A: It refuses a password anywhere, and also refuses credentials in a URL.
  - Reading B: It refuses a password or credentials only when they sit in a URL.

## `docs/decisions/when-a-worktree-may-be-removed.md`

- Sentence: Any lock but a stale agent lock, a live session, a process inside, a dirty line other than a deletion or an untracked path, or a failed read stops it.
  - Reading A: A deletion and an untracked path are both allowed; any other dirty line stops the repair.
  - Reading B: Only a deletion is allowed; any other dirty line stops the repair, and so does an untracked path.
- Sentence: An untracked git-ignored file does not.
  - Reading A: An untracked git-ignored file does not count as a hidden edit.
  - Reading B: An untracked git-ignored file does not go into the archive.
- Sentence: It goes when origin lists a branch that holds each `MERGE_HEAD`, and each stage 2 and stage 3 blob of a conflict is the blob HEAD and `MERGE_HEAD` hold at that path.
  - Reading A: Each stage 2 blob is HEAD's blob at that path, and each stage 3 blob is `MERGE_HEAD`'s blob there.
  - Reading B: Each stage 2 and stage 3 blob is a blob found in either HEAD or `MERGE_HEAD` at that path (or in both).

## `docs/decisions/where-else-judge-prints-places.md`

- Sentence: The plan prints its own UNKNOWN line and makes no call in three cases: the changed files could not be read, the base could not be read, or a diff read failed (a `git diff` of the records, or any other error, which names its exception type)
  - Reading A: The third case covers a failed `git diff` of the records and also any other error, and the line names the exception type for that other error.
  - Reading B: The third case covers only failed diff reads, whether the failure is from `git diff` or another exception raised during that read.

## `docs/decisions/windows-bash-may-be-wsl-stub.md`

- Sentence: Callers: `resolve_program()` in `hooks/_nowindow.py` (merge's `resolve_program()` calls it for `sh()`, `block()` and `after_merge()`, and `lint/report_guard.py` for its `gh api` reads), `hooks/decision_watch.py` (`claude`, so a `.cmd` shim is reached), ...
  - Reading A: The list names the callers of `find_git_bash()`, the first of which is `resolve_program()`.
  - Reading B: The list names the callers of `resolve_program()`, starting with its definition in `hooks/_nowindow.py` and who calls it.

## `docs/decisions/windows-prs-run-marked-tests.md`

- Sentence: An unmarked git-half test of part 1 therefore first shows in the daily run (or a manual run).
  - Reading A: 'Part 1' means a part of the git-half suite, such as its shard 1, so only those tests are meant here.
  - Reading B: 'Part 1' refers to some earlier split of the work, and every unmarked git-half test in it first shows in the daily run.
- Sentence: No revert lifts it.
  - Reading A: Reverting a merge does not clear the red daily that the next merge is shown.
  - Reading B: No revert happens automatically to fix the red daily.

## `docs/decisions/zero-cases-fail.md`

- Sentence: A file that `python`, `python -m` or `./` starts is a gap, also after `if`, `elif`, `while`, `until` or `!`.
  - Reading A: A file that has a checker finding and that one of these starts is a gap.
  - Reading B: Every file that one of these starts is a gap.

## `output-styles/shiv-stylisms.md`

- Sentence: After a passed round 2, or a failed round 2 whose fix verifier passed, it leads to no round 3: the change goes into a new pull request, which starts at round 1.
  - Reading A: "it" is a failed fix verifier: once round 2 has ended review, a later failed fix verifier opens no round 3, and the change moves to a new pull request.
  - Reading B: "it" is any further finding or change after review ended at round 2 (for example a later fix that needs review), which goes to a new pull request instead of round 3.
- Sentence: It builds other work only under 40 lines, when the change cannot move a verdict, one bounded command proves it, and the report names both.
  - Reading A: "both" means the report names why the change cannot move a verdict and the command that proves it.
  - Reading B: "both" means the report names the change and the command.
- Sentence: Item 734 (widening means one repo) rules the second sentence: owner, 2026-11-17 14:19 CST, scoped by owner, 2026-11-24 19:31 CST. The third sentence, the names-only bound, is the consultant's reading (2026-11-24 19:50 CST), not the owner's words.
  - Reading A: Sentences are counted from "Widening means ...": the second is "Never flag a change to the shared tool that every repo gets alike" and the third is "Also never flag ... names only swlshiv/claude-settings".
  - Reading B: Sentences are counted from "An option that widens ...": the second is "Widening means ...", which matches "widening means one repo", but then the third is not the names-only bound.
- Sentence: Flag a cost ranking with no measure only when the same reply ranks, orders or cuts work on it.
  - Reading A: The writer marks an unmeasured cost ranking as unmeasured only when the reply ranks, orders or cuts work on it.
  - Reading B: A reviewer or check reports an unmeasured cost ranking as a fault only in that case.

## `skills/ci-hygiene/SKILL.md`

- Sentence: So put the repo's test there. Else the repo's own local command, such as `make native-check` for an app, is the test.
  - Reading A: Where the repo declares no `merge.readyChecks`, its local command is the test.
  - Reading B: Where the test is not put in `merge.readyChecks`, the local command is the test.
- Sentence: so a red is blamed on a span of pull requests until the earlier run finishes.
  - Reading A: The replaced runs never ran, so a later red covers several pull requests.
  - Reading B: The blame on a span of pull requests lasts only until the earlier run finishes, and then it can be narrowed.
- Sentence: When the pull request that replaces a lane PR opens, the lane PR closes as replaced, and its branch stays, unless it is a batch member.
  - Reading A: For a batch member, the lane PR does not close when the replacing PR opens.
  - Reading B: For a batch member, the branch does not stay.
- Sentence: The tool reopens each lane it closed that is marked Dropped at the next lint pass.
  - Reading A: At the next lint pass, the tool reopens each closed lane that is marked Dropped.
  - Reading B: The tool reopens each closed lane that the next lint pass marked Dropped.
- Sentence: A split-job guard pins each suite's CI step `if:`, `shell:` and `!cancelled()`, and no env that overrides the scope.
  - Reading A: The guard also checks that no env overrides the scope.
  - Reading B: The guard pins no env value that would override the scope.
- Sentence: The rollup fails a skipped job it needs, and it does not need those jobs.
  - Reading A: 'Those jobs' are the Mac or large-matrix jobs named just before.
  - Reading B: 'Those jobs' are the daily-only or dispatch-only jobs that carry a job-level event guard.
- Sentence: The rollup reads that all-skipped run as green on the output `true` alone, once it sets `scope-skips`
  - Reading A: Only the value `true` of the output makes the rollup read the run as green.
  - Reading B: The output being `true` is enough by itself to make the run green, once `scope-skips` is set.
- Sentence: A rename edits the protection.
  - Reading A: A rename of a check job means you must edit the branch protection too.
  - Reading B: A rename changes the protection by itself.
- Sentence: A job that holds signing secrets keeps its pin only with the owner's grant.
  - Reading A: A SHA pin of a claude-settings action in such a job stays only with the owner's grant.
  - Reading B: Any existing pin in such a job (for any action or file) stays only with the owner's grant.

## `skills/ci-hygiene/merge.md`

- Sentence: A revert merged with its tree proven reads main green, so the red line stops (owner ruling `own-823-b-revert-merge-lifts-red`, 2026-11-14 15:04 CST).
  - Reading A: The merge tool stops printing its line about main's red checks.
  - Reading B: The red-main state ends as a whole, including the top lane that works on the red.
- Sentence: The owner's ruling holds the route after a PASS fix verifier (record `pr-review-record`, The review a changed head owes).
  - Reading A: The owner's ruling, kept in that record section, decides what a lane does after a fix verifier has passed.
  - Reading B: The route just described (no coordinator pick) still applies, by the owner's ruling, even after an earlier PASS fix verifier.
- Sentence: A lint red that `bin/ste-changed` passes, while it blames an old `ste-lint` pin, is not a strike (decision `action-pins-follow-sessions`).
  - Reading A: The CI lint red blames an old pin (the red comes from the old pin), and `bin/ste-changed` passes the same change.
  - Reading B: `bin/ste-changed` passes the change and itself reports that an old `ste-lint` pin is the cause.

## `skills/design-review/SKILL.md`

- Sentence: A press that waits for any other reason fails it.
  - Reading A: "it" is `ux-wait-has-reason`: a wait with no allowed reason fails that rule.
  - Reading B: "it" is `ux-act-shows-at-once`: a press that waits for a reason that `ux-wait-has-reason` does not allow fails the shows-at-once rule.

## `skills/ios-apps/SKILL.md`

- Sentence: A session whose turn is busy passes its place to the next session (owner, 2026-11-02 14:31 CST).
  - Reading A: A session that is busy when its place in the queue comes up passes that place to the next session.
  - Reading B: A session whose current chat turn is still running other work gives its queue place away, even before its place comes up.

## `skills/plain-english-map/SKILL.md`

- Sentence: A record, a `docs/map/` page and `map.config.json` need none, and a code file needs no ids.
  - Reading A: A code file needs no record ids on its decisions line just because a record names it.
  - Reading B: A code file never needs any ids on its map line, which conflicts with the MAP10 rule for ids cited in comments.

## `skills/project-ops/SKILL.md`

- Sentence: Without `--queue`, protect.py still writes the removed one-check form, and with `"protection"` merge refuses a base with no check, until the code change lands. So do not set it. Ask the owner.
  - Reading A: Do not set the shared no-check ruleset, because merge refuses a base with no check under "protection".
  - Reading B: Do not set the one-check form that protect.py writes without --queue.

## `skills/project-ops/templates/brief.md`

- Sentence: None for product code or docs.
  - Reading A: A spawn brief for product code or docs work has no marker on its first line.
  - Reading B: No Audit or other marker applies when the thing checked is product code or docs, or nothing of this kind is required for them.

## `skills/project-ops/templates/operating-model.md`

- Sentence: When the owner asks it for a standing build, it picks coordinator from that request and says the pick in one line before it starts.
  - Reading A: A session that the owner asks for a standing build takes the coordinator role on the strength of that request, and says so first.
  - Reading B: A session that is already the coordinator makes a choice based on the request (what is chosen is not clear).
- Sentence: A lane takes the lease `step-<step id>` with its one topic, and one more lease for each step it adds, so triage can see each step is live.
  - Reading A: A lane has one topic and takes the step lease for that topic.
  - Reading B: A lane passes its one topic as part of the lease take.
- Sentence: The exception is the fix that a FAIL round calls for, such as the round-1 fix, which reads done on a PASS fix verifier (claude-settings record `pr-review-record`).
  - Reading A: The round-1 review log counts as done once the fix verifier passes the fix, so this push is allowed although a done log exists.
  - Reading B: The round-1 fix itself counts as done only when the fix verifier passes, and the sentence does not say which log permits the push.

## `skills/roadmap/SKILL.md`

- Sentence: Both match the id exactly.
  - Reading A: "Both" means the session tag `cs-step:<step id>` and the open pull's branch.
  - Reading B: "Both" means the step lease `step-<step id>` and the session tag, although three ways to be live are listed before it.
- Sentence: A stale draft meets every test in this list.
  - Reading A: The sentences that follow (age, not held, no review log, head, branch, no doing step) define a stale draft.
  - Reading B: A stale draft must meet every test in the lanes-to-archive list above, and the following sentences add more tests.
- Sentence: An idle lane not to archive now reads `hold (<reason>; lane <session id>)`.
  - Reading A: An idle lane that is not to be archived at this time reads a hold line.
  - Reading B: An idle lane that is not to be archived reads, as of this change, a hold line ("now" describes new behaviour).
- Sentence: A `done` step is read too.
  - Reading A: A step with hand status `done` is also checked by this row, so it can be flagged against derived `doing`.
  - Reading B: A merged proof is also read for a step that is already `done`.
- Sentence: It is also listed when its note, why and ask hold no `Done check green on main:` (any case) with a `#N`, `PR N`, URL or commit hash right after it.
  - Reading A: This is a second, separate way to be listed: a `done` step that names a Done check is still listed if it lacks this line.
  - Reading B: This spells out what "names no Done check" means: the step is listed only when it lacks this line.

## `skills/waiting-page/SKILL.md`

- Sentence: Item 734 (widening means one repo) rules the second sentence: owner, 2026-11-17 14:19 CST, scoped by owner, 2026-11-24 19:31 CST.
  - Reading A: 'the second sentence' counts from the sentence that starts 'Widening means', so it is 'Never flag a change to the shared tool that every repo gets alike'.
  - Reading B: It is the second sentence of the bullet, the 'Widening means' definition (the item's gloss is 'widening means one repo').
- Sentence: The writer checks that one such line is there with text after the colon, not where it sits.
  - Reading A: 'such line' is the 'Departs from' or 'Waiting on' line: the writer checks it has text after the colon, not where it sits in `context`.
  - Reading B: 'such line' is an evidence line with no label (the sentence before), and the check is for one of those with text.
- Sentence: the pick guard uses it when the transcript has no `meta/page` read and no live `lease/triage` record gives a send id, which comes first.
  - Reading A: A send id from a live `lease/triage` record takes priority over every other source, the `meta/page` read included.
  - Reading B: The lease send id is only checked before the extras key; a `meta/page` read still ranks above it.
- Sentence: In a tier (an item answered on the open page), with no record the card says "Sent" and the save time, with a filled tick once `filed`, in a tier and in the Sent section.
  - Reading A: With no receipt the card shows 'Sent' and the save time; the tick appears once a receipt has `filed`; this applies in a tier and in the Sent section.
  - Reading B: The filled tick is part of the no-record card state, which cannot be true because `filed` needs a receipt.
- Sentence: A pick's comment never takes this path: step 4's `--reply-batch` answers it.
  - Reading A: 'this path' is the busy-lane path: a follow-up is never routed to a busy lane.
  - Reading B: 'this path' is the steps 1 and 2 close: a follow-up is never closed this way.
- Sentence: The writer never closes a follow-up (an answer with `followup: true`, a task with a note, or a comment-only mark, with a note that is not the legacy note and not `act: "park"` or `"close"`)
  - Reading A: The note and act conditions limit only the comment-only mark.
  - Reading B: The conditions 'with a note that is not the legacy note and not park or close' limit all three kinds of follow-up.
- Sentence: The exceptions are a decision's pick with a note and no follow-up, no comment-only mark and no owner message left uncovered:
  - Reading A: The exception is a decision's pick that has a note and is not a follow-up, not a comment-only mark, and leaves no owner message uncovered.
  - Reading B: Three separate exceptions: a decision's pick with a note and no follow-up; an answer with no comment-only mark; an answer with no uncovered owner message.
- Sentence: `counted`: it is his grant for the act that the printed label names (settings.json, the Relayed Grant entry).
  - Reading A: The label must name `settings.json` and the Relayed Grant entry for the answer to count as a grant for that settings act.
  - Reading B: The words in parentheses are an example of what a printed label can name, or name the settings entry that lets the grant take effect.

## `skills/waiting-page/host/README.md`

- Sentence: Before that, it reads `GET /repos/{owner}/{repo}` of the address's store repo, and writes only when `full_name` is that repo exactly.
  - Reading A: The repo name read comes before the page mark read that the earlier send bullets describe.
  - Reading B: The repo name read comes only before the write (the previous bullet is about `GET /state`, so "that" has no clear referent).

## `skills/waiting-page/reference/designs.md`

- Sentence: The one exception is a two-screen shot that says to open it (see `device`): its card draws it whole, fitted.
  - Reading A: It is an exception to the phone rule that a wide picture keeps reading size and slides.
  - Reading B: It is an exception to the sentences just before it (the 480px limit scaling a tall part, or showing whole only on a wider screen).

## `skills/waiting-page/reference/repo-pages.md`

- Sentence: each with `number`, `branch`, `head` and `merged`, `title` and `mergedAt` (GitHub's `merged_at`) on a merged pull, and `replacedBy` on a pull the tool closed as replaced
  - Reading A: `title` and `mergedAt` are both present only on a merged pull.
  - Reading B: `title` is on every row, and only `mergedAt` is limited to a merged pull.

## `skills/waiting-page/reference/routing-and-sessions.md`

- Sentence: A lone `mail wait` does not send a long command to the background (rule `fg-bash-while-bg`).
  - Reading A: A running `mail wait` alone does not make the guard require other long commands to run in the background.
  - Reading B: Running `mail wait` on its own does not count as a long command that must be put in the background (yet the next sentence says to use `run_in_background`).
- Sentence: It starts with `mail wait:`, never `mail: new`, so a waiting session does not read it as a message.
  - Reading A: Only the last "showing 5 of" line starts with `mail wait:`.
  - Reading B: All of the `mail wait` output (each line) starts with `mail wait:`.
```
