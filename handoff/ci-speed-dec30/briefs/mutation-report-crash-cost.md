# Lane `lane/mutation-report-crash-cost`: the mutation report stays short when a planted edit crashes a suite, and it reads TypeScript in CI

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**Why.** The owner's aim is less CI waiting time with no test dropped that can catch a break. banchi waits for this step on every manual and batch run. Pull request 6002 (a08ae444d) was to cut it. The first long run with it got slower: 36 min 44 s for two planted edits (banchi run 52181338360, job 161359397385, claude-settings@stable d16494defb, which holds 6002), against 26 min 36 s before (run 52046147570, job 160926187524). Both logs: qs/banchi-mutation-after.log and qs/banchi-mutation-before.log.

**What the new log shows.**
1. Edit `mp` (server/pipeline_routes.py:4252, And to Or) made emit_pricing.py crash after 67.7 s and cli_identify.py after 104.9 s. A crash is no kill (hooks/mutate_shared.py, rule 1 near line 702), so all other suites of the 51 ran for it, 48 of them green. The result was "crashed" either way.
2. One of them, harness/tests/t7/send_markdown.py, ran 1,787.7 s alone, 22 minutes of it as the only run left. Three cores were idle.
3. The TypeScript part reads UNKNOWN in both runs: "The skill cannot load the typescript package from .../skills/plain-english-map/scripts/lib/lazy-typescript.mjs". So no TypeScript line of banchi was ever scored in CI. banchi has typescript in app/package.json.

**Settle in the plan, with the code and the log as proof.**
- A. When may a mutant stop early after a crash? Candidates: a crash that is proven by a green run of the same suite on the clean source stops the mutant's other suites, with the verdict "crashed"; or it only holds back the suites that are slow or far; or two crashed suites do. State what the report loses: a mutant that another suite would kill by an assertion then reads crashed, not killed. Say how often that happened in the two logs and in any other run you can read (gh api, banchi and the other child repos, read only). The rule "a crash is no kill" stays unless you can show that it is wrong for this report; changing it needs the owner's word.
- B. The long tail: how a suite that takes 30 minutes stops being the last run alone. For example its named checks or families run apart (`split_suite` reads `file::family`), or the order. banchi's group files take check names as arguments (the end of harness/tests/t7/send_markdown.py). Our tool must stay general: a repo changes to fit a shared tool, never the tool to fit a repo (owner's ruling). Leave B out if A makes it rare, and say so with numbers.
- C. The TypeScript read: the cause, the fix in our action or tool that serves every child, and why no check told us. A child with TypeScript lines and no reader must not look scored. Look at how the profile's install folder is used for suites, and whether the parser can load the package from there.
No time cap anywhere (decision hang-stop: a run stops on a hang only).

**Files.** hooks/mutate_shared.py, hooks/mutate_guard.py, actions/mutation-report/action.yml, skills/plain-english-map/scripts/lib or where the loader lives, and their tests (hooks/test_mutate_ci.py, hooks/test_mutate_replay.py). Record: decision mutation-ci-report-and-replay, rewritten in place where a sentence becomes false.

**Cost.** No new long-lived process. State the new process starts per run.

**Done when:** red first for each act; the two banchi edits are replayed by a fixture that has one crashing, one killing and one slow suite, and the count of suite runs before and after is in the report; a TypeScript fixture is scored with the package only in the child's own install.
