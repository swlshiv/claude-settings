# Lane `draft-spec-parts` in swlshiv/banchi: a draft runs a heavy browser spec in parts

Repo: swlshiv/banchi. Read its CLAUDE.md first. Base: branch draft-spec-parts at ada1a46d31 (pull request swlshiv/banchi#1442, which lands first and edits the same three files).

**Why.** The owner's aim is less CI waiting time, with no test dropped that can catch a break. A draft that edits `app/tests/pricing.spec.ts` waits 1169 to 1599 s on one browser job of `lane-touched-tests.yml` (seven runs, listed in the row ci-longest-job of docs/health/compliance.md). The full run already cuts that file in two with Playwright's `--shard` (decision D328, a spec heavier than a shard's mean runs as two halves). The draft does not, for one reason: `draft_shards` in scripts/browser-scope.py says that `try.yml` takes no `--shard` flag.
The banchi session asked for a split "by moving whole cases" and set two bounds: no case is dropped or merged, and open lanes edit that file now (#1437, #1440). This route moves no case and edits no spec file, so it meets both.

**The work.**
1. `.github/workflows/try.yml`: its `specs` job can run one part of the specs. A new optional string input `shard` (such as `2/3`), on both triggers, refused before anything runs unless it is `I/N` with 1 <= I <= N, and refused with no `specs`. It reaches the shell only through `env`, quoted, and goes to Playwright as `--shard=I/N`. With `grep` too, both apply. The run's title names it.
2. `draft_shards` in scripts/browser-scope.py cuts a heavy spec into parts, each part alone on a runner, the other specs packed on the runners left, at most `DRAFT_RUNNERS` runners in all. Reuse what is there (`can_cut`, `pack_shards`, `spec_cost`, `load_spec_times`, `Plan`): one mechanism, no second one. A file is cut when its time exceeds the same threshold that the full run uses (the mean shard load of the whole table; the shard count has one home, find it). The number of parts is the smallest that brings each part under that threshold, never more than the runners that the other specs leave free, and never fewer than the packing would give without a cut. A draft with no heavy spec plans exactly as today (control).
3. `.github/workflows/lane-touched-tests.yml` passes each runner its specs and its part. Its summary job lists each spec file once and still says red when any part is red.
4. An empty part: `try.yml`'s Result step says red when no case ran. A part of a cut file must never be empty, so never cut into more parts than the file declares cases that can be counted (`can_cut` says how today). A file whose cases come from a loop: say what you do.
5. The texts that say "whole files only" say what is true now: the module docstring and `draft_shards`' docstring of browser-scope.py, the header of scripts/browser-scope-shard-selftest.py, the comments of the two workflows, decision D328 (it holds the draft rule too; no new record), CLAUDE.md's lines on `try.yml` if they list its inputs, and docs/map if a check asks for it.

**Not in this lane.** A move or edit of any `app/tests/*.spec.ts`; more runners than DRAFT_RUNNERS; a change of the full run's plan; a time cap; docs/health/compliance.md (the session updates that row after the first measured run).
Hands off: scripts/guard-scope.py, scripts/screen-freshness.mjs, scripts/serve.py, scripts/error-words-allow.json, scripts/machine-words-allow.json, scripts/docs_audit/games.py, scripts/docs_audit/code_invariants.py, .claude/rules/app.md, product code and product tests.

**Tests (the test-author's).** scripts/browser-scope-shard-selftest.py, the selftest cases inside scripts/browser-scope.py that a test-author may edit, and scripts/docs_audit/selftest_registry_scopes.py (its case "try.yml run by hand takes specs, grep, harness and make" pins the inputs). Red first, each by name for its own reason:
- a draft that edits only pricing.spec.ts plans it over more than one runner, each runner holds that file alone, and the parts are 1/N to N/N once each;
- the same with small specs beside it: at most DRAFT_RUNNERS runners, each other spec once and whole;
- two heavy specs together stay within DRAFT_RUNNERS;
- controls: no heavy spec plans as today; a spec of one test is never cut; no edited spec starts no runner;
- `try.yml` takes `shard` on both triggers, and its check of the value refuses `0/2`, `3/2`, `1/2; ls`, `a/b` and a shard with no specs (run the step's own shell text taken from the workflow file, not a copy);
- the summary's list holds each cut file once.

**Traps.** Run `python3 scripts/guard-scope.py selftest` (about 3 minutes) after a change under scripts/. This container runs as root, so scripts/reap-selftest.sh and check_photo_reclaim are red here and green in CI. A clone without `npm ci --prefix app` is red on tsc 'vite/client' and on the docs audit's hook roster item.

**Done when:** the cases above are green, `make docs-audit` (or the narrowest target that runs scripts/docs_audit) has no new red against the base, and the report gives the planned longest runner for a pricing-only draft before and after, in summed seconds of the table and as projected wall time (the job's measured 1169 to 1599 s are the base).
