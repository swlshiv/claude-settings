# Plan for step:cite-resolver-one-home (98c): brief and plan, for a refuter

## Brief, word for word

Your brief is the file C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\cite-resolver-one-home-brief.md. Read it whole and follow it. Read only; write nothing; start no heavy command.

## Plan, word for word

**PARTIAL plan for 98c ("every named thing must be real").** Two of the four checks can be raised now: the `Prior work:` check and the cite-by-id check. The other two have no meaning of "real" that the code gives, so they need the owner. Prior work can be raised with no GitHub read at spawn time. A `none` claim is backed by a search that ran in this session, using `lint/search_claims.py`, which already exists. Named things are resolved against local git.

**Premises** (all checked on origin/main 07d1cabdbd)
- P1 [notes] `citation_problem` has an `exists_only` mode, from PR 4295, and its first caller is `check_red_run`. **Holds**: rule_audit.py:241-301, check_red_run.py:252, and 9cb29499d5 is on main.
- P2 [notes] "Guard rows" use `citation_problem`. **Holds**, in strict mode: rule_audit.py:590.
- P3 [notes] stale_cites STALE001, 002, 005, 008 and 010 resolve things. **Fails in part.** STALE005 and STALE009 are prose reports, not resolvers (stale_cites.py:24-41, 56-65). STALE003 and STALE004 do resolve, and the brief leaves them out (:87-92).
- P4 [notes] Rule `search-claim-matches-search` (a Sheet check line must rest on a search that ran) resolves a named thing. **Fails.** It proves that a search ran, not that a thing exists (search_claims.py:490, :582). That makes it the home for an honest "none".
- P5 [notes] The four checks are presence-only. **Fails for two.** Prior work holds (guard_merge.py:3955-3968). The plan-refuter check holds (check_plan_refuter.py:43). Cite-by-id checks the form of a cite: it refuses a path cite (guard_cite.py:87). Brief-claim checks the form of a probe, a command line plus a result line (guard.py:1830).
- P6 [notes] building.md lists the three decisions. **Fails.** Its members are shared-savings-mandate, test-practices and spawn-searches-existing-builds. "Rewrite in place" has no decision record; it lives only as two rules: speak-rewrite-superseded-in-place (rewrite old text in place) and git-one-record-per-question. hook_catalog.py:798-813 accepts only `record:` and `ruling:` members.
- P7 [notes] Step ids resolve on the record branch. **Fails for today's briefs.** 0 of 15 `step:` cites in recent group plans are in `roadmap/data/steps` on origin/roadmap. That ref is 38366d1a, the same as the remote. Steps are now born in the ledger sheet (339 `step:` lines). feedback_guard.py:225 reads only the record branch.
- P8 [notes] There is no `Prior test:` line on main. **Holds**: git grep finds none.
- P9 [ruling] 98c is the target (owner, Dec 4 10:11 CST). Its home is NO HOME YET: only open-work sheet line 157.

**1. What exists today**

| Check | What it resolves | Tree it reads | Cost per call | Where it runs |
|---|---|---|---|---|
| rule_audit.py:241 `citation_problem` | `path::case` | a folder (check_red_run extracts the rev into a temp folder, :236-252) | 0-2 git starts; node for .mjs | lint and merge |
| ruling_home.py:478/521 | path | a blob on any ref, one batched `cat-file` | fixed count of git starts | Stop hook and feedback_guard |
| stale_cites.py:215, :624, :1472 | path, line anchor, Python name, value | blob at a rev | 3-4 git starts (doc :117-139) | merge tool only |
| guard_review_log.py:54 | commit | local repo, one `cat-file -e` per sha | 1+ git starts | guard, per call |
| check_prompt_rule_ids.py:271-277 | rule anchor, guard rule name, decision slug | work tree | no git | CI |
| check_glossary.py:171 | home path or `rule:&lt;id&gt;` | work tree | not read | CI |
| check_artifact_cites | `artifact:&lt;id&gt;` against the registry | work tree | 2 git starts for steps | CI |
| answered_claims.py:199 | waiting-page item number | record branch | at most 2 git starts, 5 s deadline | guard |
| compliance_probes.py:1557 | decision slugs | work tree | no git | probes |

Presence or form only: guard_merge.py:3948-3990 plus guard.py:1862 (Prior work), guard.py:1830 (brief-claim), guard_cite.py:87 (cite-by-id), check_plan_refuter.py:43.

**2. One shared resolver**
- Interface: `resolve(items, tree) -&gt; real | dead | unknown(reason) | unread-form`.
  - `tree` is a folder, a rev, or "any ref". Each caller keeps its own tree, so no verdict moves.
  - An unknown form passes with no refusal. A read that fails gives `unknown`, which allows with one stderr line. This follows the answered_claims.py:20-24 precedent and rule `verification-report-unknown-reads`.
- Kinds:
  - path: one batched `cat-file --batch-check`, from ruling_home.
  - `path::case`: `citation_problem` in `exists_only` mode.
  - commit: from guard_review_log.
  - branch: `for-each-ref` over local, origin and archive refs.
  - record slug: layout folder plus slug.
  - rule id: rule_audit.py:424 and :470.
  - `artifact:`.
  - step: see Q2.
  - PR: a merge subject on origin/main, else a tool result in this session's transcript, else `unknown`.
- Not folded: STALE002/008/010 name and value binding stays in stale_cites, and the answered_claims state check stays where it is.
- Import limit: the guard runs with only `hooks/` on its path, and it loads lint modules by file path (guard_search_claim.py:65-66).

**3. The four raises**
- **Prior work.** Every PR, commit, branch, path or slug the line names must resolve.
  - `none found` (or `none ...` prose) passes only when this session ran `every_state_pr_search` (:582) or an item-search whose last line is `0 hits`. That is the same backing the Sheet check uses, so `none` is never easier than naming a PR. This closes the Mac refuter's hole.
  - `n/a` and lines that name nothing refuse.
  - Cost: no network. About 1-3 git starts plus one transcript read, and only for builder or test-author spawns. The time on a loaded PC is unmeasured, so the PR measures it, with a cost test as in stale_cites CostTests.
  - Loss: a hook timeout lets the spawn through (`guard-hooks-fail-closed`).
- **Cite-by-id.** Ids in fixed positions must resolve: decision, debt or note slug, `step:`, `rule:`. Other forms pass. It runs on each commit and PR message, which is the same call that is already guarded.
- **Brief-claim and plan-refuter.** The code does not say what "real" would mean for either. See Q3.

**4. False alarms (measured with local git only)**
- 19 real Prior work lines from recent transcripts:
  - Strict `#N (state) | &lt;branch&gt; | none found` form: about 17 of 19 refused. Do not use it.
  - Resolver: every sha (8 of 8) and every path (10 of 10) resolves. 11 PRs were found merged on main, 4 are unknown locally (open or closed), and 3 lines are `none` prose that need a backing search.
  - Branches: 1 of 3 resolve now. The 2 misses may have been deleted since the brief, so they are unknown.
- Brief cites: decision slugs 17 of 17, paths 70 of 73 (one miss is my own extraction cutting a path short), steps 0 of 15 (P7).
- Merged PR bodies: not sampled. The brief names no gh call, and the GitHub MCP failed to connect.

**5. Order of work.** Each PR merges alone on its own green run or lane-lint PASS (merge-practices M3). Findings go into note files (M7).
1. Resolver home with the path, case, commit, slug and rule kinds, with `check_red_run` as a caller. Tests extend `lint/test_rule_audit.py` (test-practices P12, extend before add). Add a cost test.
2. One PR for each fold: ruling_home/feedback_guard, guard_review_log, check_prompt_rule_ids, check_glossary, check_artifact_cites, stale_cites STALE003/004. Each one's existing suite stays unchanged and green, and no case is deleted (P9).
3. Raise Prior work. Extend the `prior-work:` cases in `tests/guard/s40805-role-model.py` and `s42910-lane-step-pr.py`: dead names, `n/a`, unbacked and backed `none`, unknown PR, and timeout under a short budget (ruling 67d). Show them red with `bin/red-run` (P2) and add a `Case:` trailer (red-run-trailer-on-test-commits item 10). Each refusal names its rule (P3), and the cases the rule allows pass (P11). Add mutants in `hooks/mutate_guard.py`. Replay the transcript sample before and after; the PR states the refusal rate.
4. Raise cite-by-id the same way, after the step 3 rate is read. Then brief-claim and plan-refuter, only as Q3 decides.

**Input Needed**
- **Q1, where the resolver lives.** Goal: one home. Problem: three resolvers read three different trees, so a careless fold changes verdicts. Stake: false refusals on every spawn. Based on [read]: rule_audit.py:241, ruling_home.py:478, stale_cites.py:215. Departs from: the brief's "extend `citation_problem`'s module" — the home becomes a new `lint/` module that takes code moved from `rule_audit` and `ruling_home`, and both become callers.
  - (a, recommended) New module as above. Gain: the guard can import it without loading the audit tool or node. Lose: a fold that touches more callers.
  - (b) Extend `rule_audit`. Gain: the smallest move. Lose: the guard loads 672 lines, and the tree must be a folder.
- **Q2, which step store counts.** Goal: a `step:` cite resolves. Problem: steps are now in the ledger sheet, not only on the record branch. Stake: 15 of 15 step cites would refuse. Based on [measured]: P7. Departs from: feedback_guard.py:225, which reads the record branch only — the resolver would also read the sheet.
  - (a, recommended) Read both stores. Gain: no false alarms. Lose: one more read.
  - (b) A step cite passes as unknown. Gain: no new read. Lose: no step check at all.
- **Q3, the two raises with no "real".** Goal: 98c names four checks. Problem: brief-claim would need a transcript match of the probe command, and plan-refuter has no git trace of the refuter's run. Based on [read]: guard.py:1830, check_plan_refuter.py:43. Departs from: 98c's four raises — two now, two later.
  - (a, recommended) Raise Prior work and cite-by-id now, and plan the other two after step 3's measure. Gain: the measured part ships first. Lose: two holes stay open longer.
  - (b) Define all four now. Gain: one plan. Lose: guesses that the code cannot confirm.
- **Q4, the concept home.** Goal: the three pieces sit under one concept (owner, 10:01). Problem: "rewrite in place" has no record, so it cannot join building.md. Based on [read]: hook_catalog.py:798-813. Departs from: building.md's member list — it gains one member.
  - (a, recommended) A new decision record, `rewrite-in-place`, that cites its two rules. Gain: one concept page holds all three. Lose: one more record.
  - (b) Merge it into shared-savings-mandate. Gain: no new record. Lose: that record mixes two questions.

**Deviations**
- I ran `git fetch origin main`, as the brief asked.
- I wrote one scratch file of sample lines, `C:\Users\SHIVAM~1\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\pw.txt`. My role says to write no file.
- I ran two `git ls-remote` network reads to check branch and ref freshness.
- I started no background task.

**Next:** a refuter reads this brief and plan, then the owner answers Q1-Q4. Nothing is built before that.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\cite-resolver-one-home-brief.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\rule_audit.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\ruling_home.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\search_claims.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`
