# Brief for a Plan agent: revise the plan for step:cite-resolver-one-home to cover all four raises (owner's 101c)

Repo: swlshiv/claude-settings (checkout C:\Users\ShivamSemwal\Clones\claude-settings; `git fetch origin main` and read origin/main; write nothing; run no test suite, no cheap-lints, no heavy command: the owner's rule for every agent, it wins over a general contract line; the PC is loaded).

## Read first, whole

- The first brief: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\cite-resolver-one-home-brief.md` (the owner's 09:55, 10:01, 10:03 and 10:11 CST words are there).
- The first plan: `...\ledger\group-plans\cite-resolver-one-home-plan.md` (partial: it planned two of the four raises).
- Its refuter: `...\ledger\group-plans\cite-resolver-one-home-refuter.md` (verdict REVISE).

## The owner's ruling since (in the Sim Manager's chat)

14:11 CST Dec 4, 2026, on question 101, option 101c ("plan all four now, build one at a time. Gain: your ruling whole, in one plan. Lose: the plan-refuter check has no trace to test, so that part is a guess."): "approved".

So the plan covers all four presence-only checks (`spawn-searches-existing-builds` / the `Prior work:` line, `brief-claim-has-probe`, `cite-by-id`, `check_plan_refuter`), and the build is one PR at a time. The other two options (two now and two later) are ruled out.

## The Sim Manager's picks after the refuter (not owner rulings; re-check each against origin/main and say so if one is wrong)

- The shared resolver extends `hooks/ruling_home.py` (the guard and the Stop hook already import it; `lint/check_plan_refuter.py` already appends `hooks/` to its path), not a new module.
- A `step:` name resolves against both the record branch and the ledger sheet.
- The first raise PR does not wait for the fold PRs.

## What the revised plan must settle

1. Apply each of the refuter's fixes, or say with file and line why one is wrong:
   - Local absence of a branch, commit, PR or other-repo name gives `unknown` and passes; only a path on a known rev or a record slug can be `dead`. These rules load in every repo, so a cross-repo name is `unknown`.
   - The honest `none found`: say where its search words come from; accept only a search of pull requests in every state; include searches run by Explore agents (`agent_searches()`), since the spawner's reads usually run there.
   - Price the PR lookup (a history scan of origin/main) in git starts and seconds, or mark it unmeasured with the test that will measure it.
   - Rewrite decision `spawn-searches-existing-builds` in the raise PR (its Cost line says "No git read"; its Known holes list `n/a`).
   - New reads go in a family module, not in `hooks/guard.py` (rule `guard-split-by-family`, `.claude/rules/hooks.md`).
2. For each of the four checks, state what "real" means and how the code can test it:
   - `Prior work:` as above.
   - brief-claim: a probe line "must have run": can the transcript reader the plan uses for `none` (`searches` plus `agent_searches`) match the probe's command to a call that ran in this session or its agents? Say which roles' briefs it reads today (guard.py:1849-1853) and whether the Dec 4 incident (two sessions told the owner a `Prior test:` line existed on main; it did not) would be caught, and if not, what would catch it (that claim was in a reply to the owner, not in a brief).
   - cite-by-id: ids in fixed positions resolve; name its incident, or say plainly that it has none (rule `building-guard-needs-incident`) so the owner sees that cost before its PR.
   - plan-refuter: there is no git trace of a refuter's run. Say what trace could exist (a transcript read of an Agent call of type refuter whose prompt names the plan file; a refuter report file beside the plan) and what each costs. Mark what is a guess as a guess.
3. The order of the four PRs by incident and by relief, each PR small, merging alone, revertible, with tests first (decision test-practices P2 and P12; extend before add; the `Case:` trailer of decision red-run-trailer-on-test-commits item 10) and its refusal rate measured on a replayed sample before the next PR starts. Complete the sample: at least 20 `Prior work:` lines with one refusal rate for the resolver mode.
4. The folds (existing resolvers become callers with no verdict changed): which run beside the raises and which are not worth doing; none blocks a raise.
5. The concept home the owner leaned to at 10:01 ("conceptually maybe all three pieces themselves remain under one conceptual home too"): docs/concepts/building.md has about 26 members and only two of his three pieces; "rewrite in place" lives only as two rules. Give the options for one question to him (a new decision record, a merge into an existing record, or a concept page that may list a rule), each with Gain and Lose, and what `lint/hook_catalog.py:798-813` would need for a rule to be a member.
6. Each remaining owner question in question form: Goal, Problem with its stake, Based on with its kind, a `Departs from: <what on main> — <what changes>` line, options with Gain and Lose, the recommended one first. Ask nothing the code or his rulings already answer.

Report: a plan of at most 90 lines, big rocks only, each claim with its file and line on origin/main, or marked unknown.
