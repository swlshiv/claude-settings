# Lane `lane/touched-tests-shards`: the shared touched-tests action can split its files over runners

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The gap (mail aad94139d737 of banchi's cloud session, 19:29 CST Dec 26, 2026).** `actions/touched-tests` runs every test file that a pull request edits one after another, in one job. In banchi a draft waits on that job: 1738, 1579 and 1232 s in runs 52027561640, 52021462805 and 52010152946. The action has no input that splits its files over runners. banchi splits its browser specs already by its own `pick`.

**The work.**
1. An input such as `shard: "2/3"` (empty: all files, as today). Each shard runs its part; the parts together are exactly the whole list, each file once. The split is stable for one list of files, and balances by known seconds when the caller has them (a timing file by an input, or none): say in the plan what the simplest honest balance is. Reuse the splitter that this repo already has (hooks and lint suites are split by known seconds); no second one.
2. The printed "did not run" line names the files of the other shards, so a green shard never reads as the whole.
3. A caller's matrix needs a count: show in the snippet of skill ci-hygiene how a child sets the shards, and how it starts no empty shard. Say what a shard with no file prints and that it stays green.
4. One file of banchi, harness/tests/t7/send_markdown.py, alone took about 22 minutes. A split by file cannot cut it: say so in the snippet.

**Must stay true:** with no input the action behaves as today, for banchi and mailaudit, which call it at @stable. It fails closed on a malformed shard value. `pick_only` parts stay left out. Windows runs the same script with `python`.

**Files.** actions/touched-tests/touched_tests.py, action.yml and its suite; skills/ci-hygiene/snippets.md and the decision that owns the action.

**Cost.** No new process per shard beyond the action's own.
