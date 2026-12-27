## M01 [local tests and lints] high
from: ["life-1"]
text: Before a push, run four things only. One: the test cases you add or change, by name. Two: their red run on the old code. Three: any check you build. Four: `~/.claude/bin/cheap-lints --diff <base>`; it needs `merge.readyChecks`, and exit 2 means unknown. Run a whole test file only when it is short. Never run a whole CI job. Where the compile queue is on (a Mac, or Windows with `COMPILE_SLOTS`), run each test or build as `compile-queue run -- <command>`. Then push; the draft run proves the rest. A lane lint is owed before a merge, not before a push, and only where main has no merge queue or no CI run can prove the head.
home: ci-hygiene SKILL.md, new short section at the top, 'Where each check runs'. Rule home stays decision lanes-run-no-full-ci-job (pointer).
why: The owner asked for local tests and lints. Today it is buried in the batch step (SKILL.md:89-102), with no before-push list. Sources: decision lanes-run-no-full-ci-job:7, bin/cheap-lints:2-26, hooks/compile_queue.py:195-211.

## M02 [queue or no queue] high
from: ["life-6"]
text: Before any merge or CI step, run `gh api repos/<owner>/<repo>/rules/branches/<base>`. A rule of type `merge_queue` means a queue repo. No such rule means no queue. A failed read is unknown. A `merge_group` trigger or an organization owner does not show that the queue is on.
home: SKILL.md step 0, beside the visibility read.
why: Steps 8 and 11 and audit item 3 branch on the answer and never say how to get it. actions/queue-scope/queue-scope.sh:19-26 does this read. snippets.md:96-99 gives the command but reads another rule.

## M03 [queue or no queue] high
from: ["life-7", "docs-6"]
text: To move a repo to a queue: (1) Check it can have one: a public organization repo, or a private organization repo on GitHub Enterprise Cloud. (2) It needs hosted CI with the `all-jobs-passed` rollup. (3) Merge the child queue form to the default branch: `merge_group`, `queue-scope`, `queue-deferred`, and a rollup `if:` that admits `merge_group`. (4) From a computer session, preview `protect.py --repo <o>/<r> --check all-jobs-passed --branch main --queue`, then add `--confirm` (standing grant 'Switch on merge queues'). (5) Read the branch rules back and see `merge_queue`.
home: ci-hygiene merge file (new). snippets.md section 3b keeps the command and is pointed to. Decision main-branch-protection keeps the ruling.
why: Order is only implied today, and the code block at snippets.md:116-121 omits `--queue`. Plan limit read from GitHub docs source. Decision main-branch-protection:50 records the swlshiv org as enterprise, so its private repos can queue (not re-read; the orgs API gave 403). The compassdc plan is unknown.

## M04 [private repos] high
from: ["degen-1", "ios-adblock-1", "q_max-2", "home-7"]
text: In a private repo, read decision private-repos-no-ci before you add or restore a push, pull_request or schedule trigger. A repo that passes a strict compliance-check and ci-hygiene run may run hosted CI, and you tell the owner first. Otherwise the owner rules for that repo. While CI is off: set `merge.requiredChecks` as the decision says, name the local gate that replaces CI (for an app, `make native-check`), and record each check that reads the PR event as a debt, because it no longer judges. Keep manual release and screen workflows enabled: a disabled workflow cannot be dispatched. Read its state first.
home: SKILL.md step 0, as a pointer of two or three lines plus the CI-off checklist.
why: Four repos. The skill reads visibility only to tag billed-minute steps (SKILL.md:15-17) and never names the decision, so a session would add triggers. home has four of five workflows disabled, so app changes merge with no iOS build.

## M05 [private repos] medium
from: ["ios-adblock-10", "home-8"]
text: When you remove a push or schedule trigger, list every job, alarm, publish and record that relied on it. Give each a new runner or mark it off. Where dispatch is the only trigger, do not let a dispatch run set every scope true: diff against main, or take an input that names the suites, so a web or records check does not boot a Mac.
home: Same CI-off checklist as M04.
why: ios-adblock lost its nightly Mac backstop and alarm while decision ci-push-skips-macos:11 still claims them (checks.yml:3-4). home checks.yml:54-57 and 128-131 boot a Mac on every dispatch.

## M06 [draft and ready CI] high
from: ["life-2", "life-3"]
text: One table of stages. Draft: `scope`, the lint jobs (or nothing), and `touched`, which runs the test files the PR edits, in its own workflow. Heavy jobs skip. Ready, no queue: the heavy jobs run. Ready, queue: no heavy job starts; `queue-deferred` and `all-jobs-passed` read green. That is expected. It does not prove the suites passed, and the merge tool only enqueues such a head. Queue run: heavy jobs run. Outputs: `pr_full` is false on a draft and on a queued base. `draft_unqueued` is true on a draft with no known queue, so the rollup skips. `draft_proven` is true when the ready run can skip lint jobs.
home: SKILL.md 'Where each check runs' table. Replaces the prose in step 11.
why: The owner asked for draft, ready and merge CI. Step 11 (SKILL.md:215-233) never names the edited-tests job, and snippets.md:216-276 uses the outputs without defining them. queue-scope.sh:8-16 defines them; snippets.md:252-253 holds queue-deferred.

## M07 [merge queue CI] high
from: ["life-4"]
text: On a queued base, `merge <pr> --confirm` on a green ready head only enqueues it. GitHub then runs the `merge_group` run on the head merged with main and the entries ahead. That run is the proof of what lands. A watch wakes you on merged, red or dropped. Once the PR reads MERGED, run `merge <pr> --confirm` again for the after-merge steps. A lane-lint PASS counts for nothing here. The tool refuses to enqueue a head that clashes with an entry ahead.
home: ci-hygiene merge file.
why: The skill has no enqueue or second-confirm step. merge/merge_queue.py:10-11 (QUEUED_LINE) and enqueue_step; decision merge-needs-current-base:7-11.

## M08 [merge queue CI] high
from: ["life-5"]
text: To push to a queued PR, run `merge <pr> --take-out` (your own PR only; works in the cloud). An entry that is being built stays in. Push, pass review again, confirm again. After a drop, read the group run and the failing cases of the entries ahead, fix, and re-queue with the merge tool.
home: ci-hygiene merge file, joined with the red-queue-run lessons now at SKILL.md:290-296.
why: SKILL.md:152 names only a GraphQL dequeue, which a cloud session cannot send. merge_queue.py take_out has the REST route. The no-ask re-queue grant sits in claude-settings' .claude/CLAUDE.md, which child repos do not load: unknown whether it applies there, ask the owner.

## M09 [queue or no queue] medium
from: ["life-8"]
text: With no queue, merge a ready PR with `merge <pr> --confirm` when it merges cleanly with main and either `all-jobs-passed` is green, or the run is pending and a lane-lint PASS names the live head. A red or unknown run of the live head refuses, whatever the lint said. Merge main in only on a conflict. Main's run after the merge checks the combined tree.
home: ci-hygiene merge file, first section, beside M07, so the two cases read side by side.
why: The rule is scattered over SKILL.md:87, :95, :143-145 and :188-195. Decision merge-needs-current-base:16-28.

## M10 [after the merge] medium
from: ["life-9", "q_max-10"]
text: In a queue repo the first confirm watches the group run. The second, after MERGED, watches main's push run. The child queue form has no `push:` trigger, so it starts no run on main; add one only for work that must run there. `push-skip` also skips a push whose commit passed the queue run. Also check a deploy that a host runs by itself from main: no Actions run shows it. A migration in such a repo changes live data at merge.
home: SKILL.md step 6.
why: Step 6 (SKILL.md:69-71) covers only the push run. actions/push-skip/push-skip.py:14-18; snippets.md:223-226. q_max render.yaml migrates production on each push to main (decision a-push-to-main-migrates-prod).

## M11 [after the merge] medium
from: ["ios-adblock-8"]
text: A push or merge made with `GITHUB_TOKEN` starts no workflow, so dispatch the follow-on workflows by name. A PR that such a bot opens waits for run approval. With no required status check, auto-merge does not wait for CI. Never arm it: the job waits for the run, reads its verdict, then merges.
home: SKILL.md 'Before you skip a job', beside the no-required-check rule.
why: Real cost: ios-adblock lists went unpublished from 2026-10-12 to 2026-10-21. pin-bump.yml:36-75. The skill removed required checks (SKILL.md:416) and does not warn about this.

## M12 [scheduled runs and alarms] medium
from: ["life-10", "banchi-7"]
text: A scheduled or manual run has no PR and no `all-jobs-passed`, so nobody sees a red one. Call `ci-alarm` from a scheduled or `workflow_run` workflow and set `reader:` to the session that owns the issue. A head can also get no run at all, because GitHub can drop a `pull_request` event. Dispatch the workflow or toggle draft and ready; never push an empty commit. `ci-alarm` has an opt-in `dropped-start` input for this.
home: SKILL.md 'Opt-in templates', the ci-alarm bullet, plus one line at step 3.
why: SKILL.md:452-457 names no reader and omits dropped-start (actions/ci-alarm/action.yml:14-15). banchi waited 1,309 s and 4,141 s for starts that never came. Respect snippets.md 5b before a manual run on a PR branch.

## M13 [scheduled runs and alarms] medium
from: ["q_max-5", "mailaudit-11"]
text: A nightly full run is a spend choice, above all in a private repo, not a default. A sweep that takes hours may run on dispatch only, with the changed screens checked before ready. App test suites run in full at milestones (decision swift-tests-at-milestones). Give such a workflow one trigger on main, so a green run of another trigger never hides a red one. Never keep a job that goes red when nothing is wrong.
home: SKILL.md step 3, rewrite of 'Add a nightly full run and a manual trigger'.
why: Step 3 (SKILL.md:35-36) asks every repo for a nightly; q_max, mailaudit and degen ruled otherwise. The merge tool judges the newest main run per workflow file (mailaudit evidence, not re-read).

## M14 [concurrency] low
from: ["docs-9"]
text: A concurrency group can queue up to 100 pending runs with `queue: max`, but not with `cancel-in-progress: true`. The default keeps one pending run. Main pushes keep the default (decision test-strategy-reset).
home: SKILL.md step 4, one line.
why: SKILL.md:40-44 states only the one-pending behavior. Not tried in any repo.

## M15 [labels] medium
from: ["mailaudit-10"]
text: A label run that skips jobs becomes the newest run of the workflow and can hide a red. Either key label runs apart, or make a labeled run run every job the PR's labels and draft state call for. A label that starts a costly job tests `github.event.label.name`, so another label does not start it again.
home: SKILL.md step 4, label paragraph.
why: SKILL.md:47-51 covers cancelling only. mailaudit duo-ui.yml:54-68, screen-check.yml:61.

## M16 [scope detection] medium
from: ["q_max-11", "home-10"]
text: On a pull_request run, diff against `HEAD^1` of the merge commit (fetch depth 2), not the event's `base.sha`, which goes stale when the base moves. Run the scope script from the base commit, never the PR's own copy, and run everything when the base has none. Compare each flag with `!= 'false'`.
home: snippets.md sections 3a and 19; SKILL.md step 3 one line.
why: snippets.md:66 and the ios-apps starter both use base.sha. q_max measured the stale base (PR 513). home checks.yml:47-53. The `!= 'false'` half is already at snippets.md:538.

## M17 [scope detection] medium
from: ["banchi-10"]
text: A hand-kept list of paths that start a suite needs a check that compares it with the files the suite loads, both ways. A job that depends on a detect job uses `!cancelled()` and skips only on an explicit false, because the implicit `success()` skips it when detection fails. A narrowed run is not proof of the whole tree.
home: SKILL.md step 3.
why: Real cost in banchi: changed demo photos rebuilt nothing, and a failed gate skipped the matrix (decision D141).

## M18 [audit] medium
from: ["home-12", "q_max-9"]
text: List every test folder and every shipped build target (app scheme, image) and name the job that runs it. One with no job is a finding, or the repo records it as unproven.
home: SKILL.md 'Audit a repo', one new item.
why: Two repos have suites or images that no job runs (home debts adlist-tests-not-in-ci and apartment-not-in-ci; q_max Dockerfile). Step 22 judges test picks, not coverage.

## M19 [after the merge] medium
from: ["q_max-12"]
text: `push-skip` matches suite jobs by exact check-run name. A matrix job reads `test (1)` and a called workflow reads `x / y`, so the push then runs everything. Give the matrix one shared check name, and keep suite jobs in the workflow itself.
home: snippets.md section 20.
why: actions/push-skip/push-skip.py newest_result compares `r.get("name") == name` (verified). The skill promotes sharding and never says it defeats step 20.

## M20 [preloaded packages and cache] high
from: ["docs-1"]
text: A cache helps a later PR only if a run on the default or base branch saves it. A PR run's cache is seen only by that PR. If `push-skip` skips the suites on main, their caches may never be saved there; save them in a daily or small main job. The limit is 10 GB per repo, and unused entries go after 7 days. Check a hit in a second PR's log. Queue-run cache scope is undocumented.
home: SKILL.md step 14.
why: Step 14 (SKILL.md:241-242) says only 'cache and measure'. It interacts with step 20. From GitHub cache docs, not re-read here.

## M21 [preloaded packages and browsers] high
from: ["docs-7", "mailaudit-9", "banchi-11"]
text: Install Playwright with `actions/playwright-setup`. It takes the lockfile's version and runs no apt for Chromium, because the runner image has the libraries. Compare the install step on a cache hit and a miss before you keep a browser cache; Playwright advises against one. A self-hosted or Mac runner keeps browsers in another folder, so check that the cache holds them.
home: SKILL.md step 14, with a pointer to decision one-browser-setup-no-apt.
why: The action is only listed at SKILL.md:480. Verified claude-settings defect: action.yml caches `~/.cache/ms-playwright`, but macOS uses `~/Library/Caches/ms-playwright` (decision playwright-install-once), so a Mac cache holds nothing unless PLAYWRIGHT_BROWSERS_PATH is set. Not measured on a run.

## M22 [preloaded packages and cache] medium
from: ["q_max-8", "ios-adblock-6"]
text: Look for install scripts that download binaries; caching the npm folder does not cover them. Turn them off with the package's skip switch in the repo's `.npmrc`, so CI, cloud and image builds all get it. Cache an expensive built tool under a key of OS, arch, toolchain and pinned source SHA, read from the file that holds the pin.
home: SKILL.md step 14.
why: q_max npm ci failed behind the cloud proxy on a CUDA download (.npmrc:1). ios-adblock checks.yml:54-68 caches a built SwiftPM tool.

## M23 [preloaded packages and cache] medium
from: ["degen-13"]
text: Avoid apt where the image already has the tool. When you must use it: skip if present, set `NEEDRESTART_SUSPEND=1` with apt retries and timeouts, cache the `.deb` files by image version and save right after install, and take the verdict from the tool running, not from apt-get.
home: snippets.md, new short apt block; decision one-browser-setup-no-apt stays the Playwright home.
why: Real cost: needrestart stalled 5 min and failed runs in degen (checks.yml:347-389); slow mirrors also hit claude-settings and degen on 2026-10-26.

## M24 [runner images] medium
from: ["ios-adblock-12", "mailaudit-8"]
text: Check every interpreter and CLI a script needs against the runner image. Ubuntu has no zsh. Mac images have no XcodeGen. Guard each install with `command -v`. Pin a downloaded binary by version and SHA-256, and check it before you unpack it.
home: SKILL.md step 7 (pins). The XcodeGen and Xcode-select lines go to ios-apps.
why: Two repos. Step 7 pins actions and audit tools only.

## M25 [runner images] medium
from: ["docs-4", "banchi-11", "banchi-5"]
text: A `-latest` label changes OS with no commit. Pin an OS label where the toolchain or screenshots matter, and key caches by OS release. When a job breaks with no change, read the image version first. Standard Linux runners have 2 CPUs in private repos and 4 in public ones, so do not carry job times between them. `-large` and `-xlarge` runners are billed even in public repos.
home: SKILL.md step 1 or a short 'Runners' paragraph.
why: banchi: ubuntu-latest moved to 26.04 and broke its browser, and measured 2 against 4 cores. SKILL.md:239 says standard runners are free and nothing on labels or sizes.

## M26 [Mac runners] high
from: ["mailaudit-2", "home-1", "ios-adblock-2", "degen-3", "banchi-2"]
text: Never let a step-level skip boot a Mac or a full matrix. Three forms work. (a) `runs-on` picks the Mac label or `ubuntu-latest` from the scope output, and every step has the same condition; the job passes and needs no `scope-skips`. (b) A job-level `if:` named in `scope-skips`. (c) A cheap job emits the matrix with `fromJSON`, so an unwanted leg never starts. A container is pulled even when all steps skip, so shrink that matrix too. In form (a), any proof that reads the job must also read the flag.
home: SKILL.md step 19 and snippets.md section 19.
why: Five repos, the strongest repeat. SKILL.md:330-333 teaches only the job-level form, for daily and dispatch jobs. home checks.yml:128-150; mailaudit checks.yml:266-268; ios-adblock checks.yml:26-48. ios-adblock main pushes held a Mac 5-6 min each.

## M27 [Mac runners] high
from: ["ios-adblock-4", "banchi-6", "docs-3"]
text: Use a Mac only for what needs a Mac: xcodebuild, Apple SDK tests, checks on built output. Move shell, node and lint suites to Linux. A macOS minute costs about ten Linux minutes ($0.062 against $0.006), and each job rounds up. A product that only runs on a Mac runs its Mac checks weekly and by hand, outside the required check, with an issue on red.
home: SKILL.md step 17.
why: Step 17 slices a slow platform but never says to move platform-free suites off it. SKILL.md:238 says rounding is undocumented; the GitHub pricing page now documents it (not re-read here; send to the claim check).

## M28 [Mac runners] high
from: ["docs-2", "degen-3", "mailaudit-3"]
text: macOS slots are shared by all repos of the account: 5 on Free, Pro and Team, 50 on Enterprise, larger Macs included. Read the plan; do not copy a number from another repo. Count every run that can be live at once before you add shards, and cap one workflow with `max-parallel` so merge-gating runs get a slot.
home: SKILL.md step 15, next to 'count both first'.
why: SKILL.md:46 and :249-250 give no number. Limits verified on the GitHub limits page. Conflict: a degen comment says 5 across three repos, mailaudit says 50, and decision main-branch-protection:50 records the org as enterprise. The live plan is unread.

## M29 [Swift and Xcode] high
from: ["mailaudit-1", "home-2", "ios-adblock-3", "degen-2"]
text: For any Apple build or test job, read skill ios-apps first. Pick the runner label by the SDK and Xcode the code needs, never `macos-latest`. A newer SDK may be on a preview image labelled `xcode-N`, so check for one before you waive the compile, and record when to leave it. Check the Xcode version in the first step: an older Xcode can silently compile out newer-SDK code. A rule that finds Mac jobs by the word 'mac' misses `xcode-N`.
home: One pointer line in ci-hygiene. The text goes in ios-apps (new ci.md), and ios-apps SKILL.md:22 is corrected.
why: Four repos, and ci-hygiene never names ios-apps. home, mailaudit and degen use xcode-27; ios-apps:22 says 'Today that is macos-26' and offers only an exemption. degen run 42549211694 failed on macos-26.

## M30 [Swift and Xcode] high
from: ["mailaudit-1", "mailaudit-11", "degen-5"]
text: UI tests run on the Mac once per batch and not on the PR path. Milestone runs on a GitHub Mac run the full suite (decision swift-tests-at-milestones). A repo may run UI tests or screenshots in CI where its own record cites the owner's ruling.
home: ios-apps SKILL.md:23 and the starter comment. Needs the owner's grant (rule outcomes-stale-decision-protocol).
why: Stale sentence: ios-apps SKILL.md:23 'never in CI'. Decision swift-tests-at-milestones says a full Swift run happens on a GitHub Mac, degen does it, and mailaudit cites an owner ruling of 2026-11-08 16:50 CST (not read here).

## M31 [Swift and Xcode] medium
from: ["degen-14"]
text: The iOS starter workflow meets ci-hygiene: no `timeout-minutes`, the hang-shell default, a diff base per M16, and triggers only after the private-repo rule (M04).
home: skills/ios-apps/templates/.github/workflows/ios.yml.tmpl (a code fix, not skill prose).
why: Verified: the template sets timeout-minutes 2, 20 and 2, triggers on push and pull_request, uses base.sha and sets no hang shell. Every new app starts with audit findings.

## M32 [Swift and Xcode] high
from: ["mailaudit-3", "degen-4"]
text: xcodebuild has no shard flag. Read the test classes or methods from the sources, give each shard its own list by `-only-testing`, and balance by measured seconds. Build once per job with `build-for-testing`, then `test-without-building`. Fail a shard with an empty list, because no `-only-testing` runs everything. Count the fixed build and boot time before you add shards.
home: ios-apps ci.md; one row in snippets.md section 21 that points there.
why: Two repos at real cost: a 90 min serial degen run was cancelled (run 41792080302). snippets.md section 21 has no xcodebuild.

## M33 [Swift and Xcode] high
from: ["mailaudit-4", "ios-adblock-5", "degen-4"]
text: A green xcodebuild does not say any test ran. Fail on zero executed tests, or on a count that differs from the count in the sources (read the xcresult). List skipped and retried tests in the job summary; a pass on retry is not clean. With signing off, Keychain tests skip in CI, so record that only a signed run covers them.
home: ios-apps ci.md; ci-hygiene step 16 points to it.
why: Three repos. xcodebuild exits 0 when -only-testing matches nothing (degen native_ui_fold_run.sh:104-109).

## M34 [simulator] high
from: ["mailaudit-5", "home-9", "degen-5", "ios-adblock-3"]
text: A hosted Mac has no booted simulator, lease tool or `~/.claude`. The job picks or creates its own device from `simctl list -j`, never by a fixed name, and takes the newest runtime that lists the device type. Wait with `bootstatus` and a probe. Set `CODE_SIGNING_ALLOWED=NO` and `-collect-test-diagnostics never`. Compile other schemes with the generic destination. Fold with `duo-fold`, taken from the claude-settings action download. The no-create and lease rules are for the owner's Mac only.
home: ios-apps ci.md, with one sentence at SKILL.md:76 that limits the no-create rule to the Mac.
why: Four repos. ios-apps:76 says 'No repo creates a simulator', which a CI session would misread.

## M35 [screenshots] high
from: ["mailaudit-6", "home-5", "degen-6"]
text: For screen checks by a session with no Mac, make a capture workflow that is dispatch or one-label only and never required. Use fixture data and no secret. Open screens by a debug launch argument, not `simctl openurl`. Fix the status bar. Fail when two screens hash the same or fewer images exist than asked. Export from the xcresult or capture, upload only that folder, and keep it a few days.
home: ios-apps ci.md, pointing to home tools/screen-check.sh.
why: Three repos each built it and hit traps: openurl raises an alert, and an unopened screen shows Home. No skill text exists. A manual run on a PR head is barred by snippets.md 5b.

## M36 [local tests and lints] medium
from: ["degen-12"]
text: When a slow suite runs off CI, the script that ran it posts a commit status on the tested head, split by part, and a cheap Linux job gates the PR on it. A line in the PR body is not proof.
home: ios-apps ci.md.
why: ios-apps says UI tests run on the Mac and nothing says how CI learns the result. One repo (degen checks.yml:153-191), but it closes a gap every app repo has.

## M37 [self-hosted runners] medium
from: ["degen-11", "docs-5"]
text: A self-hosted Mac keeps files and tokens between jobs and may have no brew or keychain. Check out with `clean: true` and no persisted token, and clear scratch paths first. Never let a fork's run reach it: in a public repo the guard is the fork-approval setting, not a `runs-on` expression.
home: SKILL.md 'Public repos', one bullet, pointing to decision mac-runner-try.
why: The skill has nothing. Decision mac-runner-try says the expression is not the guard against fork code, so the raw docs-5 text ('same-repository only') is too weak on its own.

## M38 [Mac runners] low
from: ["mailaudit-12"]
text: Put the hang-shell line on Mac UI jobs. A job cancelled by hand may leave no log. Whether the hang stop catches a stuck simulator run is unmeasured.
home: ios-apps ci.md, one line.
why: One repo, cause unexplained. Step 5 already requires the hang shell.

## M39 [screenshots and browsers] high
from: ["banchi-3", "mailaudit-9"]
text: Pin time zone and locale in the browser config. Check which font the CI image really picks, because every width and layout check reads it. A screen that needs a Mac-only font needs a Mac runner, scoped to screen changes. A second platform finds real differences the first cannot.
home: ci-hygiene browsers file (new).
why: Two repos. banchi's image resolved Verdana to a CJK face and its date asserts passed on one Mac only; mailaudit's font exists only on macOS.

## M40 [browsers] high
from: ["banchi-4"]
text: Before the first CI run of a browser suite, keep a trace on failure and upload the results folder when the job is red, with the shard number in the artifact name. Scan it first if the job holds a secret (M51).
home: ci-hygiene browsers file; snippet in snippets.md.
why: Real cost: a one-in-ten flake was read from four log lines and two red runs left nothing. No upload-artifact or trace appears in the skill.

## M41 [browsers] high
from: ["banchi-5", "q_max-3", "docs-7"]
text: Before you shard a browser suite: serve a fresh production build made by the run, not the dev server. Replace fixed sleeps with one wait for a still page, or a fake clock. Set workers to the measured cores. A starved browser fails on whatever it was waiting for, so fix load before you fix asserts.
home: ci-hygiene browsers file; SKILL.md step 15 points to it.
why: Two repos at measured cost: q_max 11,584 s on the dev server against 5,552 s on a build (check counts differ); banchi runner core limits and seven sleeps.

## M42 [sharding] medium
from: ["q_max-4", "q_max-7", "banchi-5", "degen-4"]
text: Where the runner cannot balance by time or cannot shard one script: keep a per-case or per-file seconds list that one command refreshes from a CI log, never from laptop times. A cheap plan job emits the matrix, fails if a case is in zero or two groups, and gives each job its expected count. A re-cut changes which cases share state.
home: snippets.md section 21 and SKILL.md step 16.
why: Three repos built it by hand (banchi, q_max, degen). snippets.md:600 names only pytest-split for time balance.

## M43 [browsers] low
from: ["ios-adblock-11"]
text: A browser or extension run reaches CI only if Playwright is pinned in a lockfile and the browser path comes from Playwright, not a hard-coded Mac folder. A run kept on the Mac by hand is recorded as not proven by CI.
home: ci-hygiene browsers file, one line.
why: One repo.

## M44 [hangs] medium
from: ["q_max-6"]
text: Do not cure a hanging test run with `--test-force-exit` or the like. It can turn a late error into a green run. Fail the hung file by name, so the leak gets fixed.
home: SKILL.md step 5.
why: One repo at real cost: a 20 hour hang, and a measured exit 0 on a late throw.

## M45 [flaky inputs] medium
from: ["ios-adblock-7"]
text: Data that changes upstream must not decide a PR's verdict. Pin it, or move the live fetch to a scheduled job. An optional product's build gets its own non-blocking step.
home: SKILL.md step 3.
why: One repo, but it turns every PR red, unrelated ones too. The skill says this only for readme-links.

## M46 [containers] medium
from: ["banchi-1", "banchi-2"]
text: Use a job container only when decision ci-container-earns-its-pull passes. Then pin it by tag and digest, fail the build when the image's Playwright differs from the lockfile's, add what the image lacks (make, fonts), pass `--ipc=host`, and ask for bash, since the default shell is sh. A skipped job still pulls the image.
home: ci-hygiene containers section (new file), step 2 points to it.
why: Only banchi uses one, and its gain is unmeasured (the decision). The traps are real: missing make and fonts, sh shell (checks.yml:783-865, try.yml:66-71).

## M47 [containers] medium
from: ["q_max-1"]
text: For a suite that needs a database, use `services:`. Pin the image by digest, match the production version and extensions, add a health check, pull Docker Hub images through `mirror.gcr.io`, and use trust auth on the runner's loopback instead of a secret.
home: ci-hygiene containers section; snippet in snippets.md.
why: One repo, at real cost: Docker Hub rate limits and a missing extension. This is leg L1 of the container decision, which has no how-to.

## M48 [containers] high
from: ["degen-7", "degen-8", "home-11", "q_max-9", "docs-8"]
text: A repo that ships an image builds it in CI when its Dockerfile or copied files change, on the target architecture, not by emulation. Pin base images by multi-arch digest and downloads by SHA-256. Run the built image and wait for the behavior that matters; a build alone proves little. Test against the library versions the image installs. Cache layers in a registry, or `type=gha` with one scope per image, within the 10 GB cap. A deploy refuses a missing tag.
home: ci-hygiene containers section.
why: Three repos ship images (degen, home, q_max), two with images no job builds. The skill covers only container: and services: keys.

## M49 [release and secrets] high
from: ["home-4", "degen-9", "mailaudit-7", "ios-adblock-9"]
text: A release job: dispatch or main only, secrets in an environment limited to main, one concurrency group that never cancels, no auto-retry. Check out the branch tip if the tool needs it, since main can move while the run queues. Write keys under `$RUNNER_TEMP` with umask 077, mask derived values, delete in `always()`, and upload no log that can hold a secret. Keep the secret-holding publish job apart from install and build. A main-only deploy has no pre-merge proof, so alarm on its red.
home: ci-hygiene release file (new), generic rules. Apple specifics go to ios-apps ci.md.
why: Four repos wrote the same shape. The skill covers secrets for fork runs only (SKILL.md:399-412).

## M50 [release and secrets] high
from: ["home-3", "degen-9", "mailaudit-7"]
text: A fresh runner has an empty keychain, so signing creates a new Apple certificate each run, and Apple caps them. Import one stored `.p12` into a throwaway keychain, fail if a new identity appears, and delete the keychain in `always()`.
home: ios-apps ci.md.
why: Three repos; hitting the cap stops releases. home testflight.yml:103-199. ios-apps covers TestFlight from the Mac only.

## M51 [release and secrets] high
from: ["home-6", "banchi-8"]
text: Before a job uploads or publishes a folder built beside a secret, scan that folder for the secret's value, not its name. Treat a scan that could not read as a hit (grep exit 2). Gate the upload on the scan step's success, not `always()`. Keep retention short.
home: ci-hygiene release file; SKILL.md 'Public repos' points to it.
why: Two repos, one public. Scanning for names blocked banchi's first publish on a harmless message.

## M52 [release and secrets] low
from: ["degen-10"]
text: To install on the iPhone from CI, use `actions/phone-install` (skill ios-apps). Add no tool of your own.
home: Pointer only, in the composite action list. ios-apps SKILL.md:43-45 holds the rule.
why: The list at SKILL.md:474-483 omits it, and degen carries its own copy.

## M53 [release and secrets] low
from: ["banchi-9"]
text: A demo built from recorded API data goes stale with no red. Compare a digest of the wire shape and skip the publish with a notice.
home: ci-hygiene release file, one line.
why: One repo.

## M54 [cloud sessions] medium
from: ["life-11"]
text: In the cloud: run no lane lint where CI can prove the head. `merge --ready`, `--confirm` and `--take-out` work by REST. Return a PR to draft by MCP `draft: true`. There is no GraphQL and no run cancel by `gh`. Wait on the PR subscription plus a check-in. A computer session switches queues on. Whether `gh run rerun` or `gh workflow run` works in the cloud is unknown.
home: ci-hygiene merge file, one short table.
why: Spread over SKILL.md:92, :197-209 and snippets.md:370-374. hooks/route_rows.json:8-11 (not re-read).

