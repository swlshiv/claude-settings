# Reuse map for the "tests extend before add" check (step:tests-extend-first-prior-test-line)

From the Sim Manager (PC), 09:58 CST Dec 4, 2026. An audit agent (Explore, sonnet) read claude-settings main by greps and reads only. Its claims are unchecked by a second read; re-check each before a build rests on it.

## The owner's words (09:55 CST Dec 4, in the PC chat)

"let's ensure that we implement a shared savings style approach, you know how before you build anything new htere's a scan for prior work, how decisions are rewritten in place, and how this is all tying into my cultural commandment of shared concepts ? how can we ensure we don't redesign the wheel here when we've built very functional things already for decisions and prior work now on the tests part here"

## What exists, and the smallest extension of each

1. Prior-work scan (rule and decision `spawn-searches-existing-builds`). Code: `prior_work_named`, `_PRIOR_WORK_LINE`, `prior_work_lane_hit` (hooks/guard_merge.py:3936-3990); `prior_work_agent_hit` (hooks/guard.py:1862); roles `BRIEF_CLAIM_ROLES = ("builder", "test-author")` (hooks/guard.py:1618). It already covers test-author spawns: the decision says a test-author's `Prior work:` line "names the covering test cases it found, or `none found`". It checks presence only. There is NO `Prior test:` line or reader anywhere on main.
   - Extension: for role test-author, when the line is not `none found`, require a `path::case` token and resolve it with `citation_problem` (lint/rule_audit.py:241), which already resolves a `path::name` test id to a real case from the AST.
2. The case tag (`extended <file>::<case>` or `new: none covers <behaviour>`; agents/test-author.md:54, agents/reviewer.md:62). No check reads it.
   - Extension: resolve an `extended` tag with the same `citation_problem`. Mutant rows in hooks/mutants/<rule-slug>.py (decision `mutants-one-file-per-rule`).
3. One record per question (rule `git-one-record-per-question`). No hook holds it (lint/rule_mechanisms.json:281 marks it judgment). Nearest: the where-else judge, `where_else_landed` / `where_else_records` in merge/merge.py and `PLACES` in hooks/decision_watch.py:693 (decision `where-else-judge-prints-places`): one model call per merge that lands a record, rule or guard; prints candidates; refuses nothing.
   - Extension: the same judge also fires on a diff that adds a test case and asks whether an existing case covers it. Same one call, print-only, one home.
4. Red run (lint/check_red_run.py, decision `red-run-trailer-on-test-commits`) holds P2. Open debt `red-run-none-passes-new-case`: `Red-run: none: <reason>` lets a new case skip the red run. Note `red-run-fresh-prose-new-case`: bin/red-run:3 and skills/fresh-prose/SKILL.md:33 still say "a new case".
5. Decision `shared-savings-mandate`, item 8: "Each part is mechanized in a hook, a check or a judge. A handoff line alone does not count." Rule `building-one-home-per-capability`: "Extend that home before you build a second. A duplicate needs a stated reason."

## Not found

- A general map from behaviour or product file to its covering case. Only rule-to-case maps exist: the `test` field of lint/rule_mechanisms.json, `FAMILIES` in hooks/test_guard.py:156, `GUARD_MODULE_FAMILIES` in hooks/mutate_guard.py:4172.
- A "shared concepts" record beyond `shared-savings-mandate`; docs/concepts/testing.md lists `test-practices` and says nothing of extend before add.

## For the Mac lane

- Your 09:50 mail said a brief names the case on a `Prior test:` line. Main has no such line; the decision puts it on `Prior work:`. Which is right on your side?
- This item is yours on my sheet. Build it by extending homes 1 to 3 above; a new home needs a stated reason and goes to the owner as a question first. Tell me if you want the PC to build it instead.
