# Refuter's report on the plan for step:cite-resolver-one-home (98c)

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\cite-resolver-one-home-plan.md

## Plan, word for word

**Verdict: revise.** The plan reaches the outcome for Prior work. But one premise fails, the honest "none" form is not defined, and the order of the raises does not follow the incidents.

**Extra parts:** none. The input file has the brief (a pointer to `cite-resolver-one-home-brief.md`, which I read) and the plan, nothing else.

**1. Premises**
- P1 (the `exists_only` mode exists): holds. `lint/rule_audit.py:241`, `lint/check_red_run.py:252`, and 9cb29499d5 is on origin/main.
- P2 (guard rows use `citation_problem` in strict mode): holds. `rule_audit.py:590`.
- P4 (the search-claim rule proves a search ran, not that a thing exists): holds. `lint/search_claims.py:490` and `:582`.
- P5 (Prior work is presence only, brief-claim and cite-by-id check form): holds. Prior work is a pure text scan, `hooks/guard_merge.py:3955-3968`. Brief-claim checks the form of a probe, `hooks/guard.py:1830-1855`. Cite-by-id refuses a path cite, `hooks/guard_cite.py` (`CITE_REASON`).
- P6 (no record holds "rewrite in place"): the conclusion holds. But the plan's list is wrong: `docs/concepts/building.md` has about 26 members, not three. Only two of the owner's three pieces are members.
- P7 (step ids no longer resolve on the record branch): partly holds. `hooks/feedback_guard.py:225` resolves `step:` only as a blob on a ref. The ledger sheet holds 339 `step:` lines. I did not re-check the 0-of-15 count.
- P3 (which stale_cites rules resolve things) and P8 (no `Prior test:` line on main): not re-checked, so unknown.
- **Unstated premise: "absent from local git" means dead. Fails for branches, commits, PRs and other repos.**
  - A branch or commit found through a GitHub search may not be fetched yet. A merged branch is deleted after merge. A name from another repo is not in this repo at all.
  - The plan's own sample shows it: 2 of 3 branches missed. Under its kinds list, each miss refuses.
  - Fix: local absence gives `unknown` for these kinds. Only a path on a known rev, or a record slug, can be `dead`.
  - These rules load in every repo (`.claude/CLAUDE.md`), so a cross-repo name must give `unknown` too.
- **Unstated premise: the Sheet check's backing can back `Prior work: none found`. Fails.**
  - `backed()` (`search_claims.py:490-497`) takes only searches that cover the open sheet (`s.sheet`).
  - Both `backed()` and `every_state_pr_search()` (`:582`) match the claim's own terms. A bare `none found` has no terms, so nothing defines which words the search must hold.
  - An item-search reads the record stores (`DEFAULT_STORES`), not PRs, branches or main. So it cannot back "no prior build", which is what `PRIOR_WORK_REASON` asks for.
  - Fix: say where the words come from. Accept only an every-state PR search. Include `agent_searches()` (`:460`), because the spawner's reads usually run in Explore agents.

**2. Simpler route**
- Q1 is missing an option: extend `hooks/ruling_home.py`.
  - It already resolves against any ref with one batched `cat-file` (`:478-521`). The guard and the Stop hook already import it, and no lint-path hop is needed.
  - There is precedent for the other direction: `lint/check_plan_refuter.py` already appends `hooks/` to its path.
  - Fewer files than a new module. It gives up a module name that fits.
- Step 2's six fold PRs do not block the Prior work raise. That raise needs only the kinds from step 1, plus branch and PR. Run the folds next to step 3, not before it. Nothing is lost.

**3. Gaps**
- **Order against incidents (`building-guard-needs-incident`).**
  - The brief's first incident is a false "`Prior test:` line exists on main" claim, sent to the owner. Neither raise in the plan catches it: brief-claim reads only builder and test-author briefs (`guard.py:1849-1853`), and cite-by-id reads only commit and PR text. The plan does not say this.
  - Cite-by-id gets raised second with no incident named.
  - Q3's "no meaning of real" contradicts the plan's own Prior work design. A probe that "must have run" can use the same transcript reader (`searches` plus `agent_searches`) that the plan uses to back `none`.
  - Recommend: raise brief-claim second, and raise cite-by-id only once it has an incident.
- **Missing act:** rewrite decision `spawn-searches-existing-builds` in the raise PR. Its Cost line says "No git read", and its Known holes list `n/a`.
- **Missing act:** put the new reads in a family module, not in `hooks/guard.py`. `prior_work_agent_hit` sits in the dispatcher today (`.claude/rules/hooks.md`, `guard-split-by-family`).
- **Sample:** 19 Prior work lines against the brief's 20, and no single refusal rate for resolver mode.
- **Cost:** the PR lookup ("a merge subject on origin/main") is a history scan. It is not priced among the "1-3 git starts".

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\lint\search_claims.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\ruling_home.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\spawn-searches-existing-builds.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\concepts\building.md`. I started no background task.
