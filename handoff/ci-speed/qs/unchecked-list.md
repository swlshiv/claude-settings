# Shared rules that the strict run never applies to a child's whole tree

Read at claude-settings main 550ea14e8d0, Dec 26 2026. Five readers, three refuters, one critic. Classes: A no strict row, B the check skips a file kind, C the check misses a spelling, H graded by a reader only.

## Holes that held

### Hole 1
- Rule: No test or tool waits on a fixed sleep or a wall-clock bound (test-strategy-reset, point 2).
- Where: lint/find_time_pinned.py; decision test-strategy-reset
- Class: ABC, harm high
- Evidence: All paths are under main-export (main 550ea14e8d0). lint/compliance_probes.py:4764 GROUPS has no row and strict never calls find_time_pinned; no child action runs it as a check (actions/code-check/code_check.py:124 imports it only for the JS masker). lint/find_time_pinned.py:127 reads test files only; :533 PY_SLEEPS is time.sleep and asyncio.sleep; :1605 Swift matches only sleep, usleep, Thread/Task.sleep; .github/workflows/checks.yml:1627 runs it on the parent's added lines only. The hand row waiter-loops (skills/compliance-check/probes.md:50) says a lone delay is not a waiter.
- Breach that passes today: A child bin/x.py with subprocess.run(["sleep","6"]), or an old child test with time.sleep(6).
- Smallest mend: Add a strict row that runs find_time_pinned --check over the child's whole tracked tree, with tool scripts and CI files in scope and the sleep-command spelling added.
- Refuter: HOLDS. Read at export 550ea14e8d0; paths are under main-export. lint/compliance_probes.py:4764-4767 GROUPS has no row. actions/code-check/code_check.py:124 imports find_time_pinned only as a helper, and .github/workflows/checks.yml:1627 runs it on the parent only. lint/find_time_pinned.py:127 reads test files only; :533 PY_SLEEPS is time.sleep and asyncio.sleep. skills/compliance-check/probes.md:50 (hand:waiter-loops) leaves tests out and passes a lone delay.
- Hits in our repos: home-912/tools/screen-check.sh:420 `sleep 3`; mailaudit-duo/scripts/screen-check.sh:344-345 `sleep 3`; degen-deploy/app/tests/seen.spec.ts:93 waitForTimeout(11_000); degen-deploy/app/tests/pull-refresh.spec.ts:169

### Hole 2
- Rule: Use the one glossary name in code; never a retired 'not' name (speak-one-name-per-thing).
- Where: lint/check_glossary.py; strict group words
- Class: AB, harm high
- Evidence: lint/compliance_probes.py:2192-2205 reads only the child's added units when origin/main exists; lint/check_glossary.py:694-705 diffs from the merge base, and strict requires origin/main, so a clean child on main has no file read. The whole-tree branch (:2207) runs only with no base. compliance_probes.py:2231 passes prose=False (comments unread); check_glossary.py:617 reads only .py and SCRIPT extensions (no Swift or Astro). No child action runs the check.
- Breach that passes today: A child file hooks/handover_note.py already on main ('handover' is a 'not' name in GLOSSARY.md:36, read in the worktree copy) passes words as 'in shape'.
- Smallest mend: Make strict's words read the whole tracked tree, the path it already has for a child with no base.
- Refuter: HOLDS. lint/compliance_probes.py:2198 reads only added lines when origin/main exists, the whole tree only with no base (:2207), and comments are off (:2231 prose=False). No hand row or child action reads names. docs/decisions/strict-run.md, Risks, records this gap but covers nothing.
- Hits in our repos: Retired name 'gate', by word match (sense not judged): home-912/addon/adlist-publish/tests/test_run_sh.py:293; mailaudit-duo/extension/core.mjs:6; path degen-deploy/tests/server/test_tg_bookmark_delete_gate.py

### Hole 3
- Rule: A crowded list that a change adds to holds no line with more than 8 items (lists-one-line-per-item).
- Where: lint/check_list_lines.py; decision lists-one-line-per-item
- Class: AB, harm high
- Evidence: No strict row. actions/code-check/code_check.py:793-794 and :854 run it only with --list-lines, off by default, and :22-23 says action.yml has no input for it, so a child cannot turn it on. lint/check_list_lines.py:66 reads Python and shell only. docs/decisions/lists-one-line-per-item.md:23 quotes the owner asking for it to reach repos that install claude-settings, probably through the compliance check.
- Breach that passes today: A child pull request adds a 12th item to a one-line Python list and passes every child check.
- Smallest mend: Give code-check the input and turn it on, and add a strict row for crowded one-line lists in the child tree.
- Refuter: HOLDS. Paths are in the main export at 550ea14e8d0. actions/code-check/code_check.py:793-794 and :854-855 run the check only with --list-lines, and action.yml has no input for it. lint/check_list_lines.py:66 reads Python and shell only. No strict or hand row. Known debt: docs/debts/list-lines-check-unwired.md. Class A is weak, because the rule judges only a list that a change adds to. The switch and the two languages (B) are the real hole.
- Hits in our repos: Old crowded lines, not breaches until an add: ios-adblock tools/merge-chunks.py:61; degen server/spans.py:23.

### Hole 32
- Rule: A child's code-check call passes `base:`, and no shared check is narrowed or made report-only by its `with:` inputs.
- Where: ci probe item shared-checks; actions/code-check, ste-lint, zizmor
- Class: B, harm high
- Evidence: lint/compliance_probes.py:4249-4272 asks only that the `uses:` value is present. With no base, the comment check and the scope check skip and the run stays green (code_check.py:46-50; skills/ci-hygiene/SKILL.md:491-492). ste-lint takes `fail: false` and `exclude`, and zizmor takes `paths`; strict reads none of them. ci queue_bases judges only a `base:` that is present.
- Breach that passes today: `uses: swlshiv/claude-settings/actions/code-check@stable` with no `with:` block, or ste-lint with `fail: "false"`.
- Smallest mend: Make shared-checks fail a code-check step with no `base` input, and fail a ste-lint or zizmor step that turns off or narrows the check.
- Refuter: HOLDS. lint/compliance_probes.py:4262 asks only that the `uses:` value is present. An empty `base` skips the comment check (actions/code-check/code_check.py:46-50). ste-lint `fail` and `exclude` and zizmor `paths` are read by no strict row.
- Hits in our repos: Narrowed calls: iosad-218/.github/workflows/checks.yml:170 (zizmor paths); degen-deploy/.github/workflows/checks.yml:235 (ste-lint exclude). No code-check call without base.

### Hole 33
- Rule: Each shared check runs on the child's pull requests and merge queue.
- Where: ci probe item shared-checks (ci_used_actions)
- Class: B, harm high
- Evidence: lint/compliance_probes.py:4187-4231 takes `uses:` from every tracked workflow. It ignores triggers and the rollup's `needs:`, and drops only a literal `if: false`. Strict never runs code-check itself, so its whole-tree ruff, mypy, shellcheck and tsc depend on that job running.
- Breach that passes today: A workflow with only `on: workflow_dispatch` calls code-check and zizmor; shared-checks passes.
- Smallest mend: Require each shared check in a job that the rollup needs and that runs on pull_request.
- Refuter: HOLDS. compliance_probes.py:4187-4231 ci_used_actions takes uses: from every tracked workflow and drops only a literal if: false. ci_shared_checks (:4249) reads no on: or needs:. The rollup trigger items and hand:ci-rollup-needs cover only the workflow that holds the rollup.
- Hits in our repos: ios-adblock and degen checks.yml start only by workflow_dispatch, and their code-check calls still count. strict would still fail them on the pull-request item.

### Hole 34
- Rule: A suite that runs zero cases exits 1.
- Where: decision zero-cases-fail; ci-hygiene step 10
- Class: A, harm high
- Evidence: skills/ci-hygiene/SKILL.md:180 states it for any repo. No probe, audit item or action holds it. lint/check_suites_have_main.py takes `--root` (lines 164-168) but strict never calls it.
- Breach that passes today: A child tests/test_x.py with a TestCase and no `unittest.main()`: `python3 tests/test_x.py` exits 0.
- Smallest mend: Add a strict group that runs `check_suites_have_main.py --root <child>`.
- Refuter: HOLDS. Same hole as 16: skills/ci-hygiene/SKILL.md:180 states the rule, and no probe, audit item or action holds it. The other rules listed under `also` were not judged.
- Hits in our repos: see id 16
- Same hole as 16

### Hole 55
- Rule: A read that could not run is reported as unknown, never as clear or broken (rule verification-report-unknown-reads).
- Where: lint/check_unknown_reads_contract.py; hand:ci-pipe-exit; hand:ci-queue-narrowing
- Class: AH, harm high
- Evidence: lint/check_unknown_reads_contract.py is a behaviour test of the parent's own modules and no strict row calls it; only CI YAML is read by hand (skills/ci-hygiene/SKILL.md:582 ci-pipe-exit, :612 ci-queue-narrowing).
- Breach that passes today: A child check tool does `except OSError: return []` and then prints pass.
- Smallest mend: Add a hand row that reads each of the child's check and gate scripts for a failed read that ends as pass.
- Refuter: HOLDS. lint/check_unknown_reads_contract.py tests claude-settings modules only. hand:ci-pipe-exit and hand:ci-queue-narrowing read workflow YAML and scope scripts. No row reads a child's check scripts for a failed read that ends as pass. The CLAUDE.md rule is worded for reports; the parent applies it to code (check_unknown_reads_contract.py:4-13).
- Hits in our repos: not searched

### Hole 78
- Rule: Nothing judges the shared tools in bin/ and actions/ against the rules a child is judged on, so a child inherits their faults.
- Where: lint/compliance_probes.py strict; .github/workflows/checks.yml
- Class: AB, harm high
- Evidence: All paths are under main-export (550ea14e8d0). lint/compliance_probes.py:4906 only `hooks` reads the parent. The parent CI's partial checks leave gaps: .github/workflows/checks.yml:1627 (read by git show) judges only added findings; lint/find_time_pinned.py:127-142 reads sleeps in test files only; lint/check_python_floor.py:80 reads hooks and lint only; lint/check_git_arg_lists.py:25 omits actions/; lint/check_no_window_spawn.py:52-53 omits node scripts in bin/.
- Breach that passes today: bin/screen-check:184 (also 196, 213) runs `command(["sleep", WAIT])` with WAIT = "6" (line 67), and every check passes it.
- Smallest mend: Run each code rule's checker over the whole parent tree, bin/ and actions/ included, in parent CI and in the strict run.
- Refuter: HOLDS. strict reads the parent only for hooks (compliance_probes.py:4906). lint/find_time_pinned.py reads sleeps in test files only, and parent CI runs it on new findings (checks.yml:1627). bin/screen-check:184, :196, :213 sleep WAIT="6" (:67). 'Nothing judges' is overstated: parent CI runs code-check, zizmor and ste-lint on itself (checks.yml:261, :276, :1146). These files exist only in claude-settings, but children inherit them.
- Hits in our repos: parent: bin/screen-check:184, :196, :213

### Hole 80
- Rule: A claude-settings rule wins over any child text, guards and hooks included, unless a granted known exemption names it.
- Where: decision compliance-defined; supersede probe
- Class: B, harm high
- Evidence: docs/decisions/compliance-defined.md:7 'Child text is any guard, hook, CLAUDE.md line or other text'. lint/compliance_probes.py:883 rule_scope reads rule Markdown only.
- Breach that passes today: A child hook or script that lifts a shared rule, with no words in any .md.
- Smallest mend: Make supersede, or a strict hand row, read the child's tracked hooks and settings too.
- Refuter: HOLDS. rule_scope (lint/compliance_probes.py:894) takes rule Markdown only. docs/decisions/compliance-defined.md:49 names child hook and code text as not mechanized. No hand row covers it.
- Hits in our repos: none seen in child .claude/settings.json hook lines; hook script bodies not all read

### Hole 4
- Rule: A comment says what and why, never history or review rounds (building-comments-say-why).
- Where: lint/check_comment_narration.py; actions/code-check
- Class: ABC, harm medium
- Evidence: No strict row (no narration read in compliance_probes.py). It runs only in code-check on added lines (code_check.py:19-21) and is skipped, still green, with no base (code_check.py:49-51); strict asks only for the uses: line (compliance_probes.py:4182). lint/check_comment_narration.py:174 SCANNED leaves out jsx, zsh, powershell, batch, sql, jinja and YAML (lint/code_check_standard.json:25, :57, :65). The history forms at check_comment_narration.py:131-137 have no 'used to' or 'no longer'.
- Breach that passes today: An old child .py comment '# added after review', a new one in a .ps1 or .jsx file, or '# this used to retry'.
- Smallest mend: Add a strict row that runs the narration reader over whole tracked files, and add the missing languages.
- Refuter: HOLDS. actions/code-check/code_check.py:46-50 judges added lines and skips with no base. lint/check_comment_narration.py:174 SCANNED omits jsx, zsh, powershell, batch, sql, jinja and YAML. No strict row reads narration; compliance_probes.py:4182 only asks that the shared checks are wired. The 'used to' / 'no longer' point is weak, because both phrases also describe current code.
- Hits in our repos: home-912/web/thermostat.test.js:30 and :460 ('rewritten after review round 1'); home-912/ios/HomeAppTests/tests/LiveActivityWritePlanScanTests.swift:18 ('round 1, review LOW')

### Hole 5
- Rule: Each list and fact has one home inside a repo; a copy is a named exception with a check (building-one-home-per-capability).
- Where: lint/check_copied_lists.py; decision copied-lists-fail
- Class: AB, harm medium
- Evidence: Only the parent runs it (.github/workflows/checks.yml:1026). Strict's copies row (compliance_probes.py:4918) compares the child with the parent only. lint/check_copied_lists.py:201-205 reads .py, .json and workflow files only.
- Breach that passes today: Two child Python files that each spell the same 8-string list, or the same list in two TypeScript files.
- Smallest mend: Add a strict row that runs check_copied_lists.py --all --root <child>.
- Refuter: HOLDS. strict_copies (lint/compliance_probes.py:4918) runs only find_copies, child against parent. lint/check_copied_lists.py:199 kind_of reads .py, .json and workflow files only. No strict row, hand row or action runs it on a child.
- Hits in our repos: not searched

### Hole 6
- Rule: No tracked Markdown line names a file or Python name that is gone (stale-cites-at-merge).
- Where: lint/stale_cites.py; actions/ste-lint
- Class: AB, harm medium
- Evidence: Strict never calls it. actions/ste-lint/run.sh:259 checks only the pull request's range; the --tree run (run.sh:291) needs the input tree-cites, default false (actions/ste-lint/action.yml:36-44), and strict does not ask for that input. It reads Markdown only, and JS and shell names are unknown.
- Breach that passes today: A child README that cites src/old.py, deleted in a pull request merged before the repo adopted ste-lint.
- Smallest mend: Add a strict row that runs stale_cites.py --tree in the child.
- Refuter: HOLDS. actions/ste-lint/run.sh runs --tree only when tree-cites is true, and action.yml:36-44 defaults it to false. compliance_probes.py never calls stale_cites. The opt-in is deliberate (decision stale-cites-whole-tree; docs/debts/notes.md:285). hand:readme-serves-person (probes.md:28) covers the README only. The proposed mend checks paths and line anchors, not Python names.
- Hits in our repos: none found (only backticked paths in each clone's README.md and CLAUDE.md were checked)

### Hole 7
- Rule: No agent or skill file sets a model below Sonnet, and each agent file pins its role's model (agent-model-floor, agent-model-cap).
- Where: lint/check_agent_models.py; compliance_probes.strict_agents
- Class: B, harm medium
- Evidence: lint/compliance_probes.py:4930 AGENT_FILE matches only .claude/agents/<name>.md. The default list in check_agent_models.main includes skills/*/SKILL.md for the parent only, and the guard never sees a file's model key.
- Breach that passes today: A child .claude/skills/x/SKILL.md with 'model: haiku', or an agent file in a subfolder of .claude/agents.
- Smallest mend: Pass the child's tracked .claude/skills/*/SKILL.md and nested agent files to the same check in strict_agents.
- Refuter: HOLDS. lint/compliance_probes.py:4930 AGENT_FILE matches only .claude/agents/<name>.md. lint/check_agent_models.py main reads skills/*/SKILL.md only under its own checkout, and runs the pin checks only when the parent folder is `agents`. docs/decisions/agent-model-cap.md:125 names SKILL.md as covered.
- Hits in our repos: none (the child skill and agent files searched set no model key)

### Hole 8
- Rule: The all-jobs-passed job needs every job that runs on a pull request.
- Where: lint/check_all_jobs_passed.py; hand rows ci-rollup-job, ci-rollup-needs
- Class: H, harm medium
- Evidence: skills/ci-hygiene/SKILL.md:512-521 grades it by hand. The strict ci probe reads only the jobs the rollup already needs (lint/compliance_probes.py:159-160). The child action checks wiring only when the optional input workflow is set (actions/all-jobs-passed/action.yml:21-24, default empty).
- Breach that passes today: A child test job left out of needs, with a hand reading that says pass and no workflow: input.
- Smallest mend: Have the strict ci probe run all_jobs_passed_rules' child rules on each child workflow that holds the rollup.
- Refuter: HOLDS. Class H. Hand rows ci-rollup-job and ci-rollup-needs (ci-hygiene audit items 1 and 2) are the only grade. The ci probe reads only jobs the rollup already needs (lint/compliance_probes.py:3707). No child clone passes the `workflow:` input to actions/all-jobs-passed.
- Hits in our repos: mailaudit-duo/.github/workflows/checks.yml:493 milestone-proof runs on a ready PR (if: !draft) and is not in needs (:536). Its comment says this is on purpose for now.

### Hole 15
- Rule: App screen text has no STE error.
- Where: lint/ste_lint.py and lint/ui_suffixes.py, read by probe:design item `ui copy`
- Class: BC, harm medium
- Evidence: Read at 550ea14e8d0; all paths here are under . lint/ui_suffixes.py:30-47 app_files drops docs/, dot-folders, tests and every path the child's own .ste-lint-exclude names. lint/ste_lint.py:399-430 load_config takes the child's .ste.json/.ste.toml, `disable` included, and ste-disable comments suppress (ste_lint.py:1186, 1866). lint/compliance_probes.py:573-606 names text built by .js/.ts as unread, and :609-613 makes a repo with no screen suffix n/a. strict counts none of these child exemptions.
- Breach that passes today: A child adds `src/**` to .ste-lint-exclude, or builds its UI text in plain .js, and `ui copy` reads pass or n/a.
- Smallest mend: Make strict count a child's ungranted .ste-lint-exclude entry, .ste disable and ste-disable comment as a miss, then add a reader for .js/.ts screen strings.
- Refuter: HOLDS. lint/ui_suffixes.py:30 app_files drops .ste-lint-exclude paths. compliance_probes.py:586 names text built by .js/.ts as unread, and the grade is still pass. ste_lint.py load_config honours the child's .ste.json disable/enable. strict counts none. Correction to the mend: ste-disable-line with a reason is the sanctioned screen escape (decision plain-prose-lint), so it should not count as a miss.
- Hits in our repos: ios-adblock chrome/src/zap-picker.js:307 sets screen text in .js that no reader sees (not shown to be an STE error). No clone has .ste.json. degen's .ste-lint-exclude transfer/ hides no screen file.

### Hole 16
- Rule: A test file with a TestCase runs its cases when run directly (calls unittest.main).
- Where: lint/check_suites_have_main.py; decision zero-cases-fail
- Class: ABC, harm medium
- Evidence: Only the parent runs it (.github/workflows/checks.yml:1221); compliance_probes.py and arrives.md never name it. B: check_suites_have_main.py:140 reads test_*.py only, not *_test.py. C: :43 sees a TestCase only when a base name ends in `TestCase`, so a case class built on a shared base from a helper file is missed.
- Breach that passes today: A child's tests/test_api.py defines a TestCase with no unittest.main(), and its CI step `python3 tests/test_api.py` exits 0 with zero cases.
- Smallest mend: Run check_suites_have_main --root <child> in strict, with *_test.py added to its file set.
- Refuter: HOLDS. No strict row or audit item. skills/ci-hygiene/SKILL.md step 10 (about line 180) states the rule, but docs/decisions/strict-run.md says procedure steps are not graded. lint/check_suites_have_main.py:140 reads test_*.py only, and :43-45 needs a base name that ends in TestCase. The mend would false-alarm where a runner loads the file.
- Hits in our repos: No silent breach found. Several degen-deploy/tests/server files have no unittest.main (e.g. test_jd_routes.py), but degen-deploy/Makefile:115-118 runs tests/run.py, which fails a module that loads no test.

### Hole 17
- Rule: A repo's shared-resources declaration names an owner repo, a preflight and valid paths.
- Where: lint/check_shared_resources.py; decision shared-resource-owner
- Class: A, harm medium
- Evidence: lint/layout.py:978 shared_resources is the only reader. probe_layout (compliance_probes.py:427-482) never calls it, and layout._parse (layout.py:99-) does not validate the key. checks.yml:394 runs only the check's test.
- Breach that passes today: A child's .claude/layout-extras.json declares a shared machine with no preflight, or one whose preflight file is absent, and strict passes it.
- Smallest mend: Call layout.shared_resources(root) in probe_layout and report a LayoutError as a finding.
- Refuter: HOLDS. No strict row calls layout.shared_resources. Partial cover: decision shared-resource-owner:26 says a declaring repo runs the check itself, and both live declarers do. Nothing in strict asks a new declarer for that CI step. Harm is lower than claimed.
- Hits in our repos: none: home-912/.github/workflows/checks.yml:99 and degen-deploy/.github/workflows/checks.yml:246 run check_shared_resources

### Hole 18
- Rule: A feel-fix debt is closed only after a recorded device trial.
- Where: lint/check_record_slugs.py unchecked_feel_debts; decision feel-fix-waits-device-check
- Class: A, harm medium
- Evidence: check_record_slugs.py:159 and main (:561-) run it on a diff in the parent only. probe_slugs (compliance_probes.py:2000-2015) calls just record_dirs, added, tracked and too_long. No hand row names it. A deleted debt is not in the tree, so this needs a history read.
- Breach that passes today: A child iPhone app's merged pull request deletes a debt with a `**Feel.**` line and no `**Device check.**` line.
- Smallest mend: Have strict run unchecked_feel_debts over the child's main history from the rule's date.
- Refuter: HOLDS. lint/check_record_slugs.py runs unchecked_feel_debts only in main() on a diff. probe_slugs (compliance_probes.py:2000-2015) never calls it. Only parent CI runs the script (checks.yml:1251). No hand row. The incident behind the rule was in a child repo (decision feel-fix-waits-device-check).
- Hits in our repos: none found: no child debt has a Feel line now, and git log -S shows none deleted (home, degen, mailaudit)

### Hole 35
- Rule: A comment never narrates history or review rounds.
- Where: rule building-comments-say-why; code-check comment check
- Class: AB, harm medium
- Evidence: code_check.py:46-70 passes `--base`; lint/check_comment_narration.py:7 says old lines never fail. No compliance row names it. PowerShell and YAML comments are not read (check_comment_narration.py:10-13).
- Breach that passes today: A comment older than the adoption of code-check: `# Round 2 review: this was 5 s before`.
- Smallest mend: Give the lint a whole-tree mode and run it as a strict group.
- Refuter: HOLDS. The comment check fails added lines only (lint/check_comment_narration.py:7) and reads no PowerShell or YAML. GROUPS and the hand rows hold no comment row.
- Hits in our repos: none found by a narrow grep for review-round wording

### Hole 36
- Rule: A test asserts that its scope is present before it asserts on the subject (test-practices P7).
- Where: code-check scope_before_subject_check
- Class: AB, harm medium
- Evidence: code_check.py:856 runs it only when `.code-check.json` sets the key, which is off by default (test-practices.md:51). It reads added lines of JS and TS tests only (code_check.py:271-285). Strict never reads the key.
- Breach that passes today: `if (await bar.count()) { expect(bar).toBeVisible() }` in a child with no `.code-check.json`.
- Smallest mend: Make strict run scope_findings over every JS and TS test file of the child.
- Refuter: HOLDS. actions/code-check/code_check.py:856 runs it only when .code-check.json sets scope_before_subject. It reads added JS/TS test lines only. No strict or hand row. Decision test-practices P7 applies to every test. The 'also' type-check rule is covered by code-check over the whole tree, apart from the id 33 gap.
- Hits in our repos: none found by grep

### Hole 37
- Rule: Each repo's tests are split and mapped, so no file picks more than half of them and each path has a test.
- Where: test-pick probe; skills/ci-hygiene/pick_check.py
- Class: B, harm medium
- Evidence: lint/compliance_probes.py:4337-4340 passes no `--count`; pick_check.py:765 defaults to 20 and line 658 reads only the paths of the newest 20 changes. docs/decisions/strict-run.md:107 confirms it.
- Breach that passes today: A helper that picks 80% of the tests and was not changed in the last 20 merges: test-pick reads `in shape`.
- Smallest mend: On a strict run, give select every tracked non-Markdown path.
- Refuter: HOLDS. lint/compliance_probes.py:4337-4338 passes no --count. skills/ci-hygiene/pick_check.py:4 gives the default of 20, and judge() picks only the paths of those changes plus --also and planted-defect paths, so an old wide file gets no `shared` line.
- Hits in our repos: not searched

### Hole 38
- Rule: A CI step's scope `if:` also runs on non-PR events, and a failed detect job runs the check (skip only on an exact 'false').
- Where: ci-hygiene steps 3, 16 and 19
- Class: A, harm medium
- Evidence: SKILL.md:79, 281 and 313-314. Audit item 12 reads job-level `if:` only, item 23 reads queue runs only, and ci_items judges only draft and merge_group runs (compliance_probes.py:3683-3752).
- Breach that passes today: A test step with `if: needs.scope.outputs.code == 'true'`: the push run and the daily run skip the suite.
- Smallest mend: Have the ci probe evaluate step `if:` lines for push and schedule runs, and for a failed scope job.
- Refuter: HOLDS. Audit item 12 reads job-level `if:`, item 23 queue runs, and ci_items judges draft and merge_group only. The extra rules listed under this id also have no probe or audit item (self-hosted runner, SHA-256 downloads, --test-force-exit, Linux placement, manual and daily run, upload scan).
- Hits in our repos: Step `if:` with no event guard: iosad-218/.github/workflows/checks.yml:55, degen-deploy/.github/workflows/checks.yml:267. No proven skipped suite: both scope jobs default the flag to true.

### Hole 39
- Rule: A CI check that cannot read its input exits non-zero.
- Where: decision ci-unknown-is-red; ci-hygiene step 3
- Class: AB, harm medium
- Evidence: SKILL.md:76-77. No row reads a child's scripts for it; hand:ci-pipe-exit covers only `|| true` and pipes in workflow files. The shared code-check passes an unread diff itself (code_check.py:46-49, 61-63).
- Breach that passes today: A child check script does `git diff $BASE || exit 0`; or code-check runs in a shallow clone and prints `comment check: unknown` on a green run.
- Smallest mend: Fail on unknown in code-check when CI is set, and add a hand row for the child's own check scripts.
- Refuter: HOLDS. code_check.py:46-64: no base is a skip and an unread diff prints unknown, and neither fails. The scope check does the same (:275-276). This breaks decision ci-unknown-is-red. No row reads a child's scripts. hand:ci-pipe-exit greps workflows only, and hand:ci-queue-narrowing covers queue scope only.
- Hits in our repos: ios-adblock .github/workflows/checks.yml:193: the base is empty on workflow_dispatch, its only trigger, so the comment check skips and stays green.

### Hole 40
- Rule: No script polls with a sleep loop.
- Where: hand:waiter-loops (skills/compliance-check/probes.md:50)
- Class: HBC, harm medium
- Evidence: compliance_probes.py:335 WAITER_FILES limits the files to workflows, scripts/, tools/, bin/, Makefile, *.sh and action.yml. sleep_hits (5115-5125) runs a case-sensitive `git grep -e sleep`.
- Breach that passes today: deploy.ps1 with `while (!(Test-Path x)) { Start-Sleep 5 }`, or a poll loop in app/deploy.py.
- Smallest mend: Grep with `-i` over every tracked non-test code file.
- Refuter: HOLDS. Graded by hand:waiter-loops (probes.md:50), so class H. B and C hold: compliance_probes.py:335 WAITER_FILES limits the files, and :5117 is a case-sensitive `git grep -e sleep`. The hand row's own grep is case-sensitive too, so `Start-Sleep` is missed even in scripts/*.ps1.
- Hits in our repos: none (no Start-Sleep found in the four clones)

### Hole 41
- Rule: Third-party actions are pinned by SHA, checkouts set persist-credentials false, no check is piped into tail or head, and each fetch-depth 0 names its reader, in every workflow and action.
- Where: hand:ci-action-pins, ci-checkout-creds, ci-pipe-exit, ci-fetch-depth
- Class: HB, harm medium
- Evidence: SKILL.md:555-591: each item's grep names `.github/workflows/*.y*ml` only (item 8's second grep names `.github`). zizmor's default path is `.github/` (actions/zizmor/action.yml), so a root `actions/` folder is outside it.
- Breach that passes today: A child actions/build/action.yml with `uses: foo/bar@v3` or `run: lint | tail -1`.
- Smallest mend: Point each grep at every tracked action.yml and at the scripts that workflows call.
- Refuter: HOLDS. Holds in part only. SHA pins in .github/ are enforced by code: the ci shared-checks item requires zizmor@stable, and child zizmor.yml sets hash-pin. Pipe-to-tail and fetch-depth in action.yml files and scripts, and root actions/ folders, are outside audit items 14 and 16 and zizmor's default path. Hand rows: ci-action-pins, ci-checkout-creds, ci-pipe-exit, ci-fetch-depth.
- Hits in our repos: none: no tracked action.yml in the four clones, and no unpinned uses: in workflows

### Hole 42
- Rule: A repo states each tool's version once, CI matches it, and CI pins the newest Python unless a record says why.
- Where: decisions tool-pins and ci-pins-newest-interpreter; ci-hygiene step 7
- Class: A, harm medium
- Evidence: SKILL.md:146-148 says no CI job checks this yet. No probe or audit item reads .tool-versions or python-version.
- Breach that passes today: A workflow with `python-version: "3.11"` and no record that says why.
- Smallest mend: Add a lag item that compares workflow versions with .tool-versions.
- Refuter: HOLDS. skills/ci-hygiene/SKILL.md:146-148 says no CI job checks this yet. compliance_probes.py and probes.md read no .tool-versions or python-version. Decision ci-pins-newest-interpreter quotes the owner: all repos would likely adopt it.
- Hits in our repos: home .github/workflows/checks.yml:108, :154, :227 and lane-touched-tests.yml:35 use Python 3.12. No .tool-versions and no record that says why.

### Hole 56
- Rule: Each thing has one glossary name (rule speak-one-name-per-thing).
- Where: probe words (lint/compliance_probes.py probe_words)
- Class: AB, harm medium
- Evidence: lint/compliance_probes.py:2142 onward reads only added lines when a merge base exists, so at main's tip it reads nothing (docs/decisions/strict-run.md, Risks); :2231 passes `prose=False`, so comments and Markdown are never read (lint/check_glossary.py:35).
- Breach that passes today: A retired name already on the child's main, as an identifier or in a README.
- Smallest mend: Under strict, make probe_words read the whole tracked tree instead of the diff.
- Refuter: HOLDS. Same hole as 2: compliance_probes.py:2198 and :2231.
- Hits in our repos: see id 2
- Same hole as 2

### Hole 57
- Rule: An agent runs at or below its role's model, never above without a grant (rules roles-sonnet-is-the-ceiling and roles-model-per-role-table).
- Where: strict_agents; lint/check_agent_models.py
- Class: BC, harm medium
- Evidence: lint/compliance_probes.py:4930 reads only `.claude/agents/<name>.md`; lint/check_agent_models.py:121 passes any pin when the name has no role row, and :1589 skips the judge-call and `--model` reads when a path is given.
- Breach that passes today: `.claude/agents/helper.md` with `name: helper`, `model: opus` and a local-only tool list, or `claude -p --model opus` in a child script.
- Smallest mend: Have strict run check_agent_models over the whole child tree, skills and `--model` calls included, and fail an above-Sonnet pin on a name with no row.
- Refuter: HOLDS. compliance_probes.py:4930 reads top-level .claude/agents/*.md only. check_agent_models.py:121 passes any pin for a name with no role row, and :1589 runs the --model reads only with no path argument. The agent-model-cap guard does not see agent-file pins (its rule_mechanisms.json row). hand:model-raise reads settings only.
- Hits in our repos: none (no clone tracks .claude/agents; no --model opus or fable found)

### Hole 58
- Rule: Tracking, logging and timers we build run only on request, state their cost and have a test for it (rule outcomes-mechanize-rules).
- Where: lint/check_cost_pins.py; hand:local-rule-checks
- Class: AH, harm medium
- Evidence: lint/check_cost_pins.py takes `--root` but strict never calls it; hand:local-rule-checks (skills/compliance-check/probes.md:30) asks only that each local rule names a check, not what a timer or log costs.
- Breach that passes today: A child adds a hook that appends to a log on every tool call, with no reader and no cost record.
- Smallest mend: Add a hand row that lists each timer, logger and always-run hook of the child with its reader and pinned cost.
- Refuter: HOLDS. checks.yml:1256 runs check_cost_pins on the parent only, and strict has no row. hand:local-rule-checks (probes.md:30) asks for a check per local rule, not a cost or a reader. The check reads only Cost paragraphs in decisions, so a logger with no cost record would pass it even with --root.
- Hits in our repos: not searched

### Hole 59
- Rule: Cite a record by its id, never by its path or link (rule git-cite-by-id).
- Where: rule git-cite-by-id (guard cite-by-id); lint/check_artifact_cites.py
- Class: A, harm medium
- Evidence: hooks/guard_cite.py:8 reads only a commit message or pull request body; no strict row reads the tree for a path cite, and lint/check_artifact_cites.py is not called by strict.
- Breach that passes today: A child record says `see docs/decisions/sync-model.md`, or holds a claude.ai artifact link.
- Smallest mend: Add a strict row that reads tracked Markdown and comments for record paths and artifact links.
- Refuter: HOLDS. cite-by-id (hooks/guard_cite.py) reads commit and PR text only. No GROUPS entry or action calls lint/check_artifact_cites.py. The extra items under this id (map, iPhone mockup, worktree setup) show no strict or hand row on grep.
- Hits in our repos: Artifact links: degen-deploy/docs/decisions/thread-wide-media-viewer.md:17, home-912/docs/specs/SPEC.md:621. Path cites: home-912/CLAUDE.md:17, degen-deploy/CLAUDE.md:7

### Hole 63
- Rule: A scanner reads source with a parser and is tested on the string and comment traps (rule building-scanner-respects-strings).
- Where: lint/test_scanner_traps.mjs
- Class: A, harm medium
- Evidence: lint/rule_mechanisms.json points the rule at lint/test_scanner_traps.mjs, a test of the parent's scanners; no strict group or hand row names it.
- Breach that passes today: A child lint strips comments with `re.sub(r'//.*', '', line)` and has no trap case.
- Smallest mend: Add a hand row that lists each scanner of the child with its trap tests.
- Refuter: HOLDS. lint/rule_mechanisms.json:438 points at lint/test_scanner_traps.mjs, which tests parent scanners. No strict or hand row.
- Hits in our repos: mailaudit test/native-key-state.test.mjs:28 strips //.*$ by replace, blind to strings. Its trap cases were not checked.

### Hole 64
- Rule: A guard's or check's allow list points at the constant the code emits (rule building-allow-list-is-the-constant).
- Where: lint/check_landed_dirs.py
- Class: A, harm medium
- Evidence: Its only mechanism, lint/check_landed_dirs.py, compares parent files; no strict row calls it or an equal read of a child.
- Breach that passes today: A child test retypes the list of allowed error strings that the product code emits.
- Smallest mend: The whole-tree copied-lists row would catch list copies; add a hand row for the rest.
- Refuter: HOLDS. check_landed_dirs (checks.yml:1069) and check_copied_lists (checks.yml:1026) run on the parent only, and strict_copies reads only parent-to-child file copies. No hand row. The 'whole-tree copied-lists row' in the mend does not exist in this export.
- Hits in our repos: not searched

### Hole 67
- Rule: Superseded text is rewritten in place (rule speak-rewrite-superseded-in-place).
- Where: hand:readme-serves-person
- Class: AH, harm medium
- Evidence: hand:readme-serves-person (probes.md:28) covers only stale facts about shared things in CLAUDE.md; probe supersede (lint/compliance_probes.py:942) finds departures from shared rules, not stale text.
- Breach that passes today: A child record keeps the old design above an `Update:` paragraph, or a README names a removed command.
- Smallest mend: Add a hand row that reads the child's records and README for text the code no longer matches.
- Refuter: HOLDS. hand:readme-serves-person (probes.md:28) covers README through fresh-prose, so the claim is partly wrong about README. It covers CLAUDE.md only for merges, session roles and CI triggers. No row reads a child's records for superseded text.
- Hits in our repos: not searched

### Hole 71
- Rule: Each checkout has its own ports and data (rule shared-trees-own-ports-data).
- Where: hand:own-ports-data
- Class: HB, harm medium
- Evidence: skills/compliance-check/probes.md:40 is a hand row over launch.json, dev scripts, Playwright configs and dev server config.
- Breach that passes today: A child test that binds a fixed port or writes a fixed database path outside those files.
- Smallest mend: Add test fixtures and data paths to the files the row reads.
- Refuter: HOLDS. Class H: hand:own-ports-data (probes.md:40). Its file list names launch.json, dev scripts, Playwright and dev server config, not tests or fixtures.
- Hits in our repos: none (grep of child tests for fixed port binds)

### Hole 72
- Rule: Each screen is checked at every size and theme it ships in (rule verification-screens-verdict).
- Where: hand:screen-checks; probe design
- Class: H, harm medium
- Evidence: skills/compliance-check/probes.md:49 is a hand row; probe design (lint/compliance_probes.py:609) reads only that shoot.json names routes, sizes and themes.
- Breach that passes today: A new screen that no check draws passes until a reader notices it.
- Smallest mend: Have probe design compare the child's screen files with the routes in shoot.json.
- Refuter: HOLDS. Class H under hand:screen-checks (probes.md:49). probe_design (compliance_probes.py:609) reads only the routes, sizes and themes in shoot.json. A hand reading goes stale when a child file changes, so a new screen forces a re-read, but a reader still judges it.
- Hits in our repos: not searched

### Hole 79
- Rule: A script or workflow holds no waiter loop that sleeps to wait on a condition.
- Where: hand:waiter-loops; lint/compliance_probes.py sleep_hits
- Class: HBC, harm medium
- Evidence: lint/compliance_probes.py:335 WAITER_FILES covers only workflows, scripts/, tools/, bin/, Makefile, .sh and action.yml; :5115-5124 is a case-sensitive `git grep -e sleep`. Strict only checks that each such hit is cited.
- Breach that passes today: scripts/wait.ps1 loops on `Start-Sleep -s 6`, or server/app.py loops on `time.sleep(6)`.
- Smallest mend: Make sleep_hits read all code files, ignore case, and include waitForTimeout and setTimeout.
- Refuter: HOLDS. Same hole as 40: compliance_probes.py:335 and :5117; hand:waiter-loops.
- Hits in our repos: see id 40
- Same hole as 40

### Hole 81
- Rule: A repo does not exempt itself from a shared check without the owner's grant.
- Where: child .code-check.json exclude and .ste-lint-exclude
- Class: B, harm medium
- Evidence: actions/code-check/code_check.py:800 onward honours `exclude`; lint/ui_suffixes.py:30-40 honours .ste-lint-exclude; compliance_probes.py never reads .code-check.json. docs/decisions/strict-run.md counts only `known exemption` and ios-ci-exemption.json as child exemptions.
- Breach that passes today: A child lists its src/ folder in `.code-check.json` exclude and passes `shared-checks`.
- Smallest mend: Have strict list each child exclude entry and fail one that cites no dated grant.
- Refuter: HOLDS. Narrower than claimed. compliance_probes.py never reads .code-check.json, and .ste-lint-exclude (lint/ui_suffixes.py:30) has no shrink rule. But code_check.py:458-459 fails a new exclude entry after adoption. The gap is entries made at first adoption, a run with no base, and any .ste-lint-exclude line. Decision compliance-defined needs the owner's grant.
- Hits in our repos: Unjudged entries: degen .code-check.json has 16 excludes, home 6. Their grants were not checked.

### Hole 82
- Rule: A repo keeps no own copy of a shared tool such as screen-check, duo-fold, ios-ship or shoot.
- Where: decisions shared-screen-check, duo-fold-tool; lint/find_copies.py
- Class: C, harm medium
- Evidence: lint/find_copies.py:45-46 reports only near-equal files or same-named skills; docs/decisions/duo-fold-tool.md:7.
- Breach that passes today: A child tools/screen-check.sh written its own way does the same job.
- Smallest mend: Add a strict item that flags child scripts that call the low-level commands each shared tool owns (simctl io, hinge, altool).
- Refuter: HOLDS. Narrower than claimed. ios-ship is covered by the ios `ship path` item (compliance_probes.py:1677-1689), and shoot in part by the design `screenshot command` item (:630-634). screen-check and duo-fold have no item, and lint/find_copies.py reports only near-equal files or same-named skills.
- Hits in our repos: home-912/tools/screen-check.sh (own copy, 594 lines); mailaudit-duo/scripts/screen-check.sh:344-345 (own hinge fold, not bin/duo-fold)

### Hole 83
- Rule: Apple account IDs never sit in a repo.
- Where: ios probe `account ids`
- Class: BC, harm medium
- Evidence: lint/compliance_probes.py:1800 reads only project specs, pbxproj, workflows and the Makefile.
- Breach that passes today: DEVELOPMENT_TEAM=ABCDE12345 in Config.xcconfig, or teamID in ExportOptions.plist.
- Smallest mend: Read every tracked file for DEVELOPMENT_TEAM and teamID.
- Refuter: HOLDS. lint/compliance_probes.py:1800 reads specs, pbxproj, workflows and Makefile for DEVELOPMENT_TEAM only, so xcconfig, shell scripts and a teamID plist pass. The UI-test half of the extra rule is covered by the ios `slow tests` item; the full-suite half was not settled.
- Hits in our repos: none: the home and degen xcconfig files set no DEVELOPMENT_TEAM

### Hole 84
- Rule: An iOS app targets iOS 26, checks that generated tokens are current, uses Swift Testing, taps through one helper and renders every shipped size.
- Where: skill ios-apps, rows marked `by hand`, and Test shapes
- Class: A, harm medium
- Evidence: skills/ios-apps/SKILL.md:24,27,28 say `by hand`, but strict's HAND_FILES are only probes.md and ci-hygiene, so no hand row reads them.
- Breach that passes today: Tokens.swift edited by hand with no tokens-check step in CI.
- Smallest mend: Give these rows a hand marker in probes.md, or an ios item each.
- Refuter: HOLDS. probes.md:126 says the lowest iOS, tokens and test style are read by hand in a visit and strict does not ask for them. HAND_FILES (compliance_probes.py:4974) holds only probes.md and ci-hygiene. 'Renders every size' is partly covered by hand:screen-checks (probes.md:49, :104).
- Hits in our repos: None for iOS 26 (home, degen, mailaudit). Outside this list, same Test shapes section: mailaudit native/ManifestUITests/ArmedAskLongLapseUITests.swift:21 sleeps 6 s.

### Hole 88
- Rule: A CI or lint run stops only on a hang, never on total time.
- Where: ci probe `hang-stop`; decision hang-stop
- Class: BC, harm medium
- Evidence: lint/compliance_probes.py:3980-4002 reads timeout-minutes, the step shell and the checkout silence stop only.
- Breach that passes today: `run: timeout 300 npm test`, or playwright.config.ts with `globalTimeout`.
- Smallest mend: Also flag `timeout` commands and runner-wide time caps in configs and scripts CI calls.
- Refuter: HOLDS. The ci hang-stop read (compliance_probes.py:4002 onward) covers timeout-minutes, the step shell and the checkout silence stop only, so `timeout 300 cmd` passes. Audit item 20 (hand:ci-hang-unread) covers only unused actions and remote workflows. The globalTimeout example is weak: test-practices P5 calls a per-suite limit a hang guard.
- Hits in our repos: none (no timeout command in child .github)

### Hole 92
- Rule: A suite that runs zero cases fails.
- Where: decision zero-cases-fail; lint/check_suites_have_main.py
- Class: AB, harm medium
- Evidence: Not in GROUPS; no hit for unittest or zero tests in compliance_probes.py or the hand tables. The record does not name child repos.
- Breach that passes today: A child test_x.py has a TestCase and no unittest.main, and CI runs `python test_x.py`.
- Smallest mend: Run check_suites_have_main over the child in strict.
- Refuter: HOLDS. No GROUPS entry or hand row runs check_suites_have_main. The rule reaches child CI through skills/ci-hygiene/SKILL.md:277 (a case set that selects nothing must fail). hand:ci-shard-guard is n/a with no shards. The record itself names no child repo.
- Hits in our repos: none: degen files without unittest.main run through tests/run.py, which fails an empty module (about :106)

### Hole 93
- Rule: A check's allow list points at the constant the code emits, and an unread input reads as unknown, never as clear.
- Where: rules building-allow-list-is-the-constant, verification-report-unknown-reads
- Class: A, harm medium
- Evidence: lint/check_unknown_reads_contract.py and check_landed_dirs.py read parent files only; no strict row. Child scope of the second rule is our reading.
- Breach that passes today: A child health script catches a failed read and prints OK.
- Smallest mend: Add one hand row for the child's own checks and guards.
- Refuter: HOLDS. Holds for the allow-list half. lint/check_landed_dirs.py reads parent files only, lint/check_copied_lists.py runs only in parent CI (checks.yml:1026), and no strict or hand row names a child allow list. The unknown-read half is the same hole as id 21 (UNSURE there).
- Hits in our repos: not searched

### Hole 95
- Rule: Several shared rules are graded only by a reading that a session writes, not by code.
- Where: hand rows in skills/compliance-check/probes.md and ci-hygiene 'Audit a repo'
- Class: H, harm medium
- Evidence: Hand rows: tests-first, local-rule-checks, lane-worktrees, own-ports-data, main-by-pr, branch-protection, record-files, records-page, silent-undo, label-runs, screen-checks, waiter-loops, folder-rules, module-tests, design-records, cited-id-names, child-prose-ste, model-raise, readme-serves-person, and the ci-* audit items. docs/decisions/strict-run.md says the tool cannot check that a quote answers its row.
- Breach that passes today: A `pass` reading with a real quoted line that does not answer the row passes strict.
- Smallest mend: Turn the rows a script can decide into probes, starting with waiter-loops, own-ports-data and ci-action-pins.
- Refuter: HOLDS. Same hole as 53, over more rows. strict checks that a quote is on the cited line, not that it answers the row (docs/decisions/strict-run.md, 'The tool cannot check').
- Hits in our repos: not searched
- Same hole as 53

### Hole 9
- Rule: A record's Cost sentence pins each file and count with a test or says unmeasured (outcomes-mechanize-rules, cost-line-pinned).
- Where: lint/check_cost_pins.py
- Class: AB, harm low
- Evidence: Only the parent runs it (.github/workflows/checks.yml:1256); no strict row. It reads decision records only (lint/check_cost_pins.py:313-315), not debts, and a record with no Cost line at all is not flagged.
- Breach that passes today: A child decision that says 'Cost: one file written per run.' with no test.
- Smallest mend: Add a strict row that runs check_cost_pins.py --root <child>.
- Refuter: HOLDS. lint/check_cost_pins.py reads decision records only. Only the parent runs it (.github/workflows/checks.yml:1256). No strict or hand row. The global rule outcomes-mechanize-rules asks each record for a cost that a test proves, so it reaches child records.
- Hits in our repos: Candidate only, check not run: mailaudit docs/decisions/milestone-runs-full-suite.md:39 states counts with no 'unmeasured' mark.

### Hole 10
- Rule: A record cites an artifact as artifact:<id>, never by its link (waiting-data-in-repo).
- Where: lint/check_artifact_cites.py
- Class: ABC, harm low
- Evidence: skills/waiting-page/reference/copies-and-accounts.md:105-110 applies it to any repo, but only the parent's CI runs it (.github/workflows/checks.yml:379-384) and strict has no row. lint/check_artifact_cites.py:117 reads only decisions and debts (plus roadmap steps), not notes, CLAUDE.md or README; :40 matches only claude.ai/artifact and claude.ai/code/artifact links (other link forms are my unverified C guess).
- Breach that passes today: A child docs/decisions/x.md with a bare https://claude.ai/artifact/abc link.
- Smallest mend: Add a strict row that runs check_artifact_cites.py --root <child> --steps list.
- Refuter: HOLDS. Class A holds: no strict row, and checks.yml:379-384 runs it on the parent only, while skills/waiting-page/reference/copies-and-accounts.md:105-108 states the rule for a repo's records. Class B is refuted: that text names decisions and debts, which lint/check_artifact_cites.py:117 reads. The other link forms (C) are unchecked.
- Hits in our repos: degen-deploy/docs/decisions/thread-wide-media-viewer.md:17 (bare claude.ai artifact link)

### Hole 20
- Rule: A repo states each tool version once in its root .tool-versions, and CI and machines match it.
- Where: lint/check_tool_pins.py; decision tool-pins
- Class: A, harm low
- Evidence: docs/decisions/tool-pins.md:51-54 says no CI job runs the check and that other repos take it through the lint action, which is not built. skills/ci-hygiene/SKILL.md:146 states the rule, says no CI job checks it, and no audit item grades it.
- Breach that passes today: A child has no .tool-versions and its workflows set different python-version values.
- Smallest mend: Add a strict item that requires a root .tool-versions and equal versions in each workflow.
- Refuter: HOLDS. docs/decisions/tool-pins.md:24 says the concept applies to every repo, and :51 lists the child wiring as not built. No strict row, hand row or audit item mentions .tool-versions.
- Hits in our repos: All four children lack a root .tool-versions but state versions in workflows, e.g. home-912/.github/workflows/checks.yml:108, degen-deploy/.github/workflows/checks.yml:208, mailaudit-duo/.github/workflows/checks.yml:100

### Hole 22
- Rule: A retired name appears in no tracked file or path.
- Where: lint/check_retired_names.py; GLOSSARY.md table `Retired names`
- Class: A, harm low
- Evidence: GLOSSARY.md:127 (read with git show) bans them in any tracked file. The probes read the table only to suggest a new id for a dead `rule:` cite (compliance_probes.py:906-915, 940). probe_words reads the `## Terms` table instead (check_glossary.py:73). Outside my slice but large: with an origin/main, probe_words reads only added lines (compliance_probes.py:2142-, check_glossary.py:679-), so by the code it reads no file on a clean main and says in shape. Not run.
- Breach that passes today: A child CLAUDE.md says `override pass`, or a child script names `merge_gate`.
- Smallest mend: Have probe_words read the whole tracked tree, with the Retired names rows added to its table.
- Refuter: HOLDS. probe_words reads only the `## Terms` table, and with an origin/main only added lines (lint/compliance_probes.py:2198-2222). docs/decisions/strict-run.md:162 admits it. The `## Retired names` table (GLOSSARY.md at 550ea14e8d0; the export lacks the file) is never read for a child. Most retired names are claude-settings code ids, so only the prose ones matter in a child.
- Hits in our repos: home-912/records/smart-home-design.md:3 and home-912/records/ha-mcp.md:38 use the retired name "owner's word"

### Hole 28
- Rule: Each rule has a hook or check, or says why not.
- Where: lint/rule_audit.py; rule outcomes-mechanize-rules
- Class: H, harm low
- Evidence: rule_audit reads the parent only (probes.md:19). Child local rules are graded by hand:local-rule-checks (probes.md:30), which allows n/a.
- Breach that passes today: A child rule that cites a check nothing runs, if the reader misses it.
- Smallest mend: Keep the hand row, since a code read would need a mechanism map in each child.
- Refuter: HOLDS. Class H only. hand:local-rule-checks (skills/compliance-check/probes.md:30) covers it by reading; probes.md:19-20 says rule_audit reads the parent only.
- Hits in our repos: not searched

### Hole 29
- Rule: A child's Markdown has no STE error.
- Where: lint/ste_lint.py, actions/ste-lint
- Class: H, harm low
- Evidence: Hand row hand:child-prose-ste (probes.md:55) is the only whole-tree read. The ste-lint action fails only on changed lines by default, and the design probe reads screen files only.
- Breach that passes today: An old STE error in a child README, under a reading that quotes a run which missed it.
- Smallest mend: Add a strict probe that runs ste_lint --fail-on error over the child's tracked Markdown.
- Refuter: HOLDS. Class H: hand:child-prose-ste (skills/compliance-check/probes.md:55) is the only whole-tree read. The design probe's `ui copy` reads screen files only, and actions/ste-lint fails changed lines by default.
- Hits in our repos: not searched

### Hole 30
- Rule: A label or status word shows once on a screen (ux-label-once).
- Where: lint/label_once.py; docs/design/checklist.md:19
- Class: HB, harm low
- Evidence: probe:design does not run it. Hand row hand:screen-checks (probes.md:49, n/a allowed) asks for a check per screen; only the prose at probes.md:101 sends the reader to the checklist. label_once skips controls and table cells.
- Breach that passes today: A child screen shows `Blocking` twice and its screen check does not look for repeats.
- Smallest mend: Name the label_once run in the screen-checks row itself.
- Refuter: HOLDS. Holds as class H only, under hand:screen-checks. probes.md:49 itself says to read docs/design/checklist.md (not only :101), and the checklist has ux-label-once with label_once.py. No code grades it. The B part is not a hole: label_once.py skips controls and table cells by design.
- Hits in our repos: not searched

### Hole 43
- Rule: An assert never reads the real date or time zone.
- Where: decision test-practices P5
- Class: AC, harm low
- Evidence: test-practices.md:86 says find_time_pinned lists no date or time-zone read, and strict does not run it at all.
- Breach that passes today: `assert due_date > datetime.date.today()` in a child test.
- Smallest mend: Teach find_time_pinned the date reads and run it in the strict group of item 1.
- Refuter: HOLDS. docs/decisions/test-practices.md:31 (P5) says an assert never reads the real date or time-zone offset, marked as a reading and not the owner's words. :86 says find_time_pinned lists no date read, and strict runs no such check.
- Hits in our repos: none clear

### Hole 44
- Rule: No CI step caps its time.
- Where: ci probe item hang-stop; decision hang-stop
- Class: C, harm low
- Evidence: lint/compliance_probes.py:4002-4003 reads only the `timeout-minutes` key. Whether the ruling also bans a `timeout` command is my reading of 'remove all time caps' (SKILL.md:112-113).
- Breach that passes today: `run: timeout 600 npm test`.
- Smallest mend: Flag a `timeout` or `gtimeout` command in a run script.
- Refuter: HOLDS. lint/compliance_probes.py:4002 matches only the `timeout-minutes` key. Decision hang-stop says no CI job or step has a time cap, and a `timeout N` command in a run script is one.
- Hits in our repos: none in child workflows

### Hole 45
- Rule: No Playwright install runs apt.
- Where: playwright probe (PW_FILE)
- Class: B, harm low
- Evidence: lint/compliance_probes.py:1052-1053 reads no .py, .mjs, .js, .ps1, .bash or extensionless bin/ script.
- Breach that passes today: scripts/setup.mjs runs `execSync('npx playwright install --with-deps')`.
- Smallest mend: Add those code files to PW_FILE.
- Refuter: HOLDS. compliance_probes.py:1052-1053 PW_FILE lists no .py, .js, .mjs, .ts, .ps1, .bash or extensionless file. package.json scripts are read. Decision one-browser-setup-no-apt lists this as a known limit.
- Hits in our repos: none found

### Hole 46
- Rule: Each xcodebuild test run sets -collect-test-diagnostics never.
- Where: ios probe item test diagnostics
- Class: B, harm low
- Evidence: lint/compliance_probes.py:1649 and 1786 read only workflows, Makefile and *.sh.
- Breach that passes today: bin/uitest (no extension) or a composite action runs `xcodebuild test` without the flag.
- Smallest mend: Add action.yml files and shebang scripts to that file list.
- Refuter: HOLDS. lint/compliance_probes.py:1649 takes only Makefile and *.sh as scripts, and runners are those plus workflows. Composite action.yml, extensionless scripts and .py runners are not read.
- Hits in our repos: none found

### Hole 49
- Rule: A tracked Markdown file cites no path or line that the tree does not hold.
- Where: actions/ste-lint (stale_cites)
- Class: A, harm low
- Evidence: actions/ste-lint/run.sh:259 checks the changed range; line 288 runs `--tree` only with `tree-cites: true`, off by default. No strict group runs stale_cites.
- Breach that passes today: An old child doc cites src/old.py:40 after the file was deleted.
- Smallest mend: Run `stale_cites.py --tree` as a strict group.
- Refuter: HOLDS. actions/ste-lint/run.sh:288 runs `stale_cites.py --tree` only with tree-cites true, and action.yml:36-41 defaults it to false. No strict group runs it. hand:readme-serves-person (probes.md:28) reaches README through fresh-prose only, not other docs.
- Hits in our repos: not searched

### Hole 51
- Rule: Excel repos run the shared excel checks over the whole repo.
- Where: excel probe
- Class: B, harm low
- Evidence: lint/compliance_probes.py:1877-1885 matches only the `uses:` text. It reads no `root`, `checks`, `if:` or trigger, and strict never runs excel_checks.py.
- Breach that passes today: excel-checks with `checks: ascii-source` only.
- Smallest mend: Run excel_checks.py over the child from the probe.
- Refuter: HOLDS. compliance_probes.py:1877-1885 matches the uses: text only. It reads no checks, root, if or trigger, and strict never runs excel_checks.py. Caveat: I found no record that says 'all checks over the whole repo'; probes.md asks only that a workflow uses the action.
- Hits in our repos: not searched (no Excel file in the four clones)

### Hole 52
- Rule: No workflow or script arms auto-merge or merges a PR outside the merge tool.
- Where: hand:main-by-pr (probes.md:41)
- Class: HC, harm low
- Evidence: Its grep lists `gh pr merge`, `enablePullRequestAutoMerge` and `pulls/.../merge` only.
- Breach that passes today: A step `uses: peter-evans/enable-pull-request-automerge@<sha>`.
- Smallest mend: Add third-party auto-merge actions and `mergePullRequest` to the grep.
- Refuter: HOLDS. Class H: hand:main-by-pr (probes.md:41). Its pass condition covers any merge or auto-merge arm, but its grep misses the `enable-pull-request-automerge` action and GraphQL `mergePullRequest`. No probe reads auto-merge.
- Hits in our repos: iosad-218/.github/workflows/pin-bump.yml:48 `gh pr merge` (the row's grep does find this one)

### Hole 53
- Rule: The other CI audit rules are graded only by a reader's quote.
- Where: hand rows of ci-hygiene 'Audit a repo' and probes.md
- Class: H, harm low
- Evidence: Strict checks that the quote is on the cited line, not that it answers the row (compliance_probes.py:5068-5113; strict-run.md 'The tool cannot check'). Rows: ci-rollup-job, ci-rollup-needs, ci-required-checks, ci-pr-types, ci-heavy-on-draft, ci-run-groups, ci-token-scope (top-level permissions only), ci-pr-target, ci-job-ifs, ci-done, ci-audit-step, ci-shard-guard, ci-longest-job, ci-hang-unread, ci-coverage, ci-queue-narrowing, label-runs.
- Breach that passes today: A reading quotes one good workflow line while a second workflow breaks the row.
- Smallest mend: Move the rows with a fixed YAML shape (token scope, pr-target, persist-credentials) into the ci probe.
- Refuter: HOLDS. Class H for the remainder, but the list is overstated. Code already grades part of ci-pr-types (compliance_probes.py:3699), ci-heavy-on-draft (:3707 draft-skip), ci-run-groups (group-clash, draft state), ci-audit-step (shared-checks) and a missing rollup (:4295). Token scope, pr-target, shard guard, coverage and the rest rest on the hand rows.
- Hits in our repos: not searched

### Hole 60
- Rule: A record slug is 32 characters or fewer, and no branch allocates a number (rule git-slug-then-claim-number).
- Where: probe slugs; hand:record-files
- Class: A, harm low
- Evidence: lint/compliance_probes.py:2004 grades only added files; :2014 prints old long slugs in a line that judge() does not count; hand:record-files (probes.md:43) also says `no added slug`.
- Breach that passes today: A 50-character record name already on the child's main passes.
- Smallest mend: Make probe_slugs grade the old long slugs as a gap under strict.
- Refuter: HOLDS. compliance_probes.py:2010-2015 grades added files only. Old long slugs print on a line that judge() does not count. The exemption for old files is deliberate (check_record_slugs.py:5), so the real gap is a long slug added after the rule and merged past the warning.
- Hits in our repos: mailaudit docs/debts/native-packages-labels-stay-after-failed-refresh.md (48 characters, added 2026-12-02). Long names: mailaudit 14, degen 3, home 1.

### Hole 61
- Rule: Comments say what and why, with no history or review narration (rule building-comments-say-why).
- Where: actions/code-check; lint/check_comment_narration.py
- Class: ABC, harm low
- Evidence: lint/check_comment_narration.py:7 fails only added lines and strict has no row (ci shared-checks only asks that code-check is wired); :9 languages leave out YAML, Makefile and PowerShell; :161 `PR` needs 3 or more digits.
- Breach that passes today: An old `# round 2: changed after review` line, a YAML workflow comment that narrates a fix, or `# fixed in PR #42`.
- Smallest mend: Give the check a whole-tree mode, add the missing languages, and call it from strict.
- Refuter: HOLDS. Same hole as 4: added lines only, the same missing languages, and no strict row (lint/check_comment_narration.py:174; code_check.py:46-50).
- Hits in our repos: see id 4
- Same hole as 4

### Hole 62
- Rule: A brief or plan never caps lanes by a guessed number (rule parallelism-no-guessed-lane-cap).
- Where: probe lanecap
- Class: BC, harm low
- Evidence: lint/compliance_probes.py:665 reads only plan folders and Markdown with `brief` in the name; LANE_CAP (:342) wants the number beside fixed phrasings.
- Breach that passes today: `Run at most 3 lanes` in the child's CLAUDE.md, or `cap lanes at 3` in a brief.
- Smallest mend: Read the rule files, agent files and skills too, and add the `lanes at N` and `max lanes N` spellings.
- Refuter: HOLDS. lint/compliance_probes.py:665 reads only plan folders and *brief* Markdown. LANE_CAP (:342) does not match 'cap lanes at 3' or 'max lanes 3'. No hand row covers CLAUDE.md or agent files for caps.
- Hits in our repos: none found

### Hole 66
- Rule: The old notes file takes deletes only, and each finding has its own file (rule roles-findings-are-debts-or-notes).
- Where: lint/check_record_slugs.py; hand:record-files
- Class: AH, harm low
- Evidence: lint/check_record_slugs.py:15 judges only lines a branch adds, and strict's slugs probe (lint/compliance_probes.py:2000) calls only the slug-length read; hand:record-files (probes.md:43) covers one file per record.
- Breach that passes today: A child keeps adding lines to docs/debts/notes.md, already on main.
- Smallest mend: Extend hand:record-files to ask whether the old notes file has grown since the notes folder came.
- Refuter: HOLDS. check_record_slugs.py runs the new-note-line read only in main() on a diff. probe_slugs does not call it. hand:record-files (probes.md:43) does not ask about notes.md.
- Hits in our repos: degen commit 02412791e, on origin/main, edited a line in docs/debts/notes.md (1 added, 3 deleted), after docs/notes existed.

### Hole 68
- Rule: A printed refusal remedy never names the forbidden target (rule git-remedy-never-names-target).
- Where: hooks/test_guard.py
- Class: A, harm low
- Evidence: lint/rule_mechanisms.json points at a case in hooks/test_guard.py, which reads the parent's guard only.
- Breach that passes today: A child hook refuses a push to main and prints `run git push origin main --force-with-lease`.
- Smallest mend: Add a hand row, n/a allowed, for a child that has its own guards.
- Refuter: HOLDS. lint/rule_mechanisms.json points only at a parent guard test (hooks/test_guard.py). No strict or hand row reads a child guard's remedy text. Low harm.
- Hits in our repos: none: the one child refusal found, home-912/tools/light-read-guard.py, names no forbidden target

### Hole 70
- Rule: Only the owner raises the agent model cap (rule roles-opus-override-guarded).
- Where: hand:model-raise
- Class: HB, harm low
- Evidence: skills/compliance-check/probes.md:33 greps only .claude/settings.json and settings.local.json.
- Breach that passes today: A child workflow sets `CLAUDE_CODE_SUBAGENT_MODEL: opus` in its env.
- Smallest mend: Grep the whole tracked tree in that row.
- Refuter: HOLDS. Class H: hand:model-raise (probes.md:33) greps only .claude/settings.json and settings.local.json, so a model set in workflow env is not read.
- Hits in our repos: none (no SUBAGENT_MODEL in child .github or .claude)

### Hole 73
- Rule: Plain STE prose in the child's docs (rule output-write-in-ste).
- Where: hand:child-prose-ste; probe design ui copy
- Class: HB, harm low
- Evidence: skills/compliance-check/probes.md:55 is a hand row over `*.md`; only screen text is read by code (probes.md:56); code comments and other prose are not read.
- Breach that passes today: Filler-heavy code comments or a .txt help file.
- Smallest mend: Have strict run ste_lint over the child's `*.md` itself.
- Refuter: HOLDS. Class H only: hand:child-prose-ste (probes.md:55) covers the whole tree's *.md, and code reads only changed .md and screen text. Class B is refuted: comments are left out on purpose (docs/decisions/source-prose-lint-ships-dark.md).
- Hits in our repos: not searched

### Hole 74
- Rule: Each cited id has a short plain name (rule speak-cite-id-plus-gloss).
- Where: hand:cited-id-names
- Class: HB, harm low
- Evidence: skills/compliance-check/probes.md:54 is a hand row whose greps all use `--include=*.md`.
- Breach that passes today: A bare `# see D-570` in a code or workflow comment.
- Smallest mend: Drop the Markdown-only filter from the row's greps.
- Refuter: HOLDS. hand:cited-id-names (probes.md:54) greps *.md only. The rule text sets no file limit. My reading that it covers code comments is not backed by a record; its named mechanism, report_guard, judges replies.
- Hits in our repos: none: no bare D-number in child code comments

### Hole 75
- Rule: Records are one file each, one folder per kind (rule git-record-own-file-per-kind).
- Where: hand:record-files
- Class: H, harm low
- Evidence: skills/compliance-check/probes.md:43; no code row grades it.
- Breach that passes today: A single docs/decisions.md that holds many records.
- Smallest mend: Have the layout probe fail a multi-record file.
- Refuter: HOLDS. Class H under hand:record-files (probes.md:43). The example is partly caught by code: probe_layout (compliance_probes.py:427) reports a missing core docs/decisions folder, so a lone docs/decisions.md fails once rolled out. A many-record file inside or beside the folder stays hand-only.
- Hits in our repos: none (no docs/decisions.md or docs/debts.md in the clones)

### Hole 76
- Rule: Folder-only CLAUDE.md sections load by path (rule tokens-folder-rules-load-by-path).
- Where: hand:folder-rules
- Class: H, harm low
- Evidence: skills/compliance-check/probes.md:51; judgment only.
- Breach that passes today: A long iOS-only section in the child's root CLAUDE.md.
- Smallest mend: None needed: the rule needs a reader.
- Refuter: HOLDS. Class H: hand:folder-rules (probes.md:51). It needs judgment.
- Hits in our repos: not searched

### Hole 86
- Rule: The shared shoot command takes a repo's screenshots, with no own script.
- Where: design probe `screenshot command`; decision shoot-is-one-shared-command
- Class: B, harm low
- Evidence: lint/compliance_probes.py:630 passes on .claude/shoot.json alone and ignores any own command it found.
- Breach that passes today: .claude/shoot.json plus scripts/screenshot.mjs that still runs.
- Smallest mend: Grade partial when an own screenshot command exists beside the config.
- Refuter: HOLDS. lint/compliance_probes.py:630 passes `screenshot command` when .claude/shoot.json exists, whatever own command was found.
- Hits in our repos: none: home-912 `make shoot` calls the shared shoot (Makefile:39)

### Hole 87
- Rule: Playwright is installed through the shared action, with no apt step.
- Where: playwright probe; decision one-browser-setup-no-apt
- Class: BCA, harm low
- Evidence: lint/compliance_probes.py:1052 PW_FILE omits .py/.js/.mjs/.ts; :1054 PW_APT needs a space before --with-deps on one line. No item asks for the shared action.
- Breach that passes today: tools/setup.py runs ["playwright","install","--with-deps"], or the flag sits on a continued line.
- Smallest mend: Read all code files, join continued lines and accept list-form arguments.
- Refuter: HOLDS. compliance_probes.py:1054 PW_APT needs the flag after white space on one line, so list-form arguments and backslash-continued lines pass. The 'no item asks for the shared action' part is not a hole: the action is only the remedy (probes.md:48).
- Hits in our repos: none found
- Same hole as 45

### Hole 90
- Rule: A record slug is 32 characters or fewer.
- Where: slugs probe; rule git-slug-then-claim-number
- Class: A, harm low
- Evidence: lint/compliance_probes.py:2010 grades only added files; actions/claude-md-cites/action.yml:42 runs it --report-only. check_record_slugs.py exempts existing files on purpose.
- Breach that passes today: A child lane merges a 40-character slug past the warning; strict then lists it as old.
- Smallest mend: Fail a long slug added after the repo adopted the rule, or make the action blocking.
- Refuter: HOLDS. actions/claude-md-cites/action.yml:42 runs slugs with --report-only, and compliance_probes.py:2010-2015 then treats the merged long slug as old and does not count it.
- Hits in our repos: see id 60
- Same hole as 60

### Hole 91
- Rule: A comment says what code does and why, never history.
- Where: rule building-comments-say-why; lint/check_comment_narration.py
- Class: AB, harm low
- Evidence: actions/code-check/code_check.py:46-70 judges added lines only; the checker reads Python, JS/TS, Astro, Swift and shell only; no strict group.
- Breach that passes today: An old `# changed after review round 2` comment, or any such comment in a .ps1 or workflow file.
- Smallest mend: Add a whole-tree mode to the checker and run it in strict.
- Refuter: HOLDS. Same hole as 4: code_check.py:46-50 judges added lines only, and no strict group reads old comments.
- Hits in our repos: see id 4
- Same hole as 4

### Hole 94
- Rule: A recovery control does not depend on the state it recovers, and each thing we build that tracks or logs states a cost that a test pins.
- Where: decision recovery-independent-of-state; rule outcomes-mechanize-rules; lint/check_cost_pins.py
- Class: A, harm low
- Evidence: No strict group or hand row; check_cost_pins takes --root and is not run on a child.
- Breach that passes today: A child record claims a cost that no test pins.
- Smallest mend: Run check_cost_pins --root <child> in strict, and leave recovery to a hand row.
- Refuter: HOLDS. The cost half is the same hole as 58 (checks.yml:1256, parent only). The recovery half has no strict group or hand row either.
- Hits in our repos: not searched
- Same hole as 58

## Not settled

### Hole 11
- Rule: A run is stopped or cut only by an outsider's or the owner's number (outsider-fixed-numbers).
- Where: lint/find_time_pinned.py fixed-number; decision outsider-fixed-numbers
- Class: A, harm medium
- Evidence: lint/find_time_pinned.py:111 reads fixed-number only under --check --base, run only on the parent (.github/workflows/checks.yml:1627); no strict row and no child action. The record does not say whether the rule binds child repos, and its home hooks/limits.json is the parent's.
- Breach that passes today: Child code subprocess.run(cmd, timeout=30).
- Smallest mend: Ask whether the rule binds children; if it does, add a whole-tree strict row for fixed numbers.
- Refuter: UNSURE. Code gap is real: fixed-number is read only under --base on the parent (lint/find_time_pinned.py fixed-number), with no strict row. Reach to children is unsettled: the record names no child repo, its home hooks/limits.json is the parent's, and its own open question (docs/decisions/outsider-fixed-numbers.md:200) leaves 'anywhere' undecided for some numbers.
- Hits in our repos: Only if the rule binds children: home-912/tools/asc-certs.py:135; degen-deploy/ops/lan-check.py:21

### Hole 19
- Rule: A helper program that a hook, mod or tool starts opens no console window.
- Where: lint/check_no_window_spawn.py; decision spawns-use-no-window
- Class: ABC, harm medium
- Evidence: Only the parent runs it (checks.yml:1122); the probes never name it. B: check_no_window_spawn.py:52-53 PY_DIRS/JS_DIRS are claude-settings folders, so a child's scripts/, tools/ or server/ would be skipped even with --root. C: :34 does not scan os.system, os.popen or getoutput.
- Breach that passes today: A child's tools/sync.py calls subprocess.run(['git', ...]) with no flag and pops a window on the owner's Windows machine.
- Smallest mend: Run it in strict on the child over all tracked Python and JS, with the child's own way of passing the flag accepted.
- Refuter: UNSURE. The code facts hold: parent only, PY_DIRS is claude-settings folders (lint/check_no_window_spawn.py:52-53), and os.system is not scanned (known debt nowindow-scan-misses-os-system). docs/decisions/spawns-use-no-window.md says 'helper programs that hooks, mods and tools start' but names no child, and its design is all claude-settings. The scope needs the owner.
- Hits in our repos: none for os.system or os.popen in the degen and home tools; no child workflow runs on Windows; subprocess calls exist in degen-deploy/tools, and whether they ever run on Windows is unknown

### Hole 21
- Rule: A read that could not run is reported as unknown, never as clear or broken (as code does it).
- Where: lint/check_unknown_reads_contract.py; rule verification-report-unknown-reads
- Class: A, harm medium
- Evidence: The check drives claude-settings' own functions only (its docstring), and skills/compliance-check/probes.md:19-20 says it cannot target a child. The hand:ci-pipe-exit row (ci-hygiene SKILL.md:582) covers only a CI step that hides a failure.
- Breach that passes today: A child's health script catches a failed request and prints OK.
- Smallest mend: Add one hand row that asks, for each child health or status check, what it prints when its read fails.
- Refuter: UNSURE. lint/check_unknown_reads_contract.py drives parent code only (probes.md:20). The CLAUDE.md sentence is worded for a session's report. The CI form for code is id 39 (ci-unknown-is-red). No record I read binds a child's non-CI health script. hand:ci-pipe-exit and hand:ci-queue-narrowing cover CI steps only.
- Hits in our repos: not searched

### Hole 65
- Rule: A guard is trusted only after it goes red on its defect (rule verification-trust-guard-after-red).
- Where: hand:tests-first
- Class: AH, harm medium
- Evidence: The mechanism hooks/mutate_shared.py is parent-only; hand:tests-first (skills/compliance-check/probes.md:32) reads the last 40 commits for test order, not each child guard for a red proof.
- Breach that passes today: An older child lint has tests that only feed clean input.
- Smallest mend: Add a hand row that names, for each child guard or check, the case that goes red.
- Refuter: UNSURE. The rule is about when a session trusts a guard. A tree holds no red run to grade. hand:tests-first (probes.md:32) covers the last 40 commits only, and no row asks each older child guard for a red case.
- Hits in our repos: not searched

### Hole 89
- Rule: Only an outsider's or the owner's number may stop or alter a run.
- Where: decision outsider-fixed-numbers; find_time_pinned fixed-number
- Class: ABC, harm medium
- Evidence: lint/find_time_pinned.py:146-150 reads non-test Python only and only under --base; no strict group. docs/debts/fixed-number-scan-misses-forms.md lists missed spellings. The record does not name child repos; its owner words say 'anywhere' (line 24).
- Breach that passes today: A child tool with `requests.get(url, timeout=30)`.
- Smallest mend: Once child scope is ruled, run the fixed-number read over the child's whole tree for all languages.
- Refuter: UNSURE. Same rule and same scan scope as 11. Child reach is not settled by the record.
- Hits in our repos: see id 11
- Same hole as 11

### Hole 12
- Rule: An iPhone mockup uses the system font, safe-area insets and folded-then-unfolded Duo frames (skill ios-apps).
- Where: lint/check_ios_mockup.py
- Class: A, harm low
- Evidence: lint/check_ios_mockup.py:26 says it is not a CI check over a repo's design folder; only designer sessions run it on new pages. probe_ios (lint/compliance_probes.py:1639) and probe_design (:609) do not read mockups, and no hand row names them.
- Breach that passes today: A tracked child mockup set in Georgia with no env(safe-area-inset-*).
- Smallest mend: Have the strict ios group run the check on the child's tracked mockup pages.
- Refuter: UNSURE. No strict, action or hand row reads mockups. But lint/check_ios_mockup.py:26 says it is deliberately not a CI check over a design folder, and skills/ios-apps/SKILL.md:159 has the designer run it on each new mockup. The rule is worded for drawing a new page, so an old page may not be a breach. Whether it binds the tracked tree is the owner's call.
- Hits in our repos: home: 17 tracked docs/design pages have no safe-area-inset, such as docs/design/duo-folded-blockers.html. Their age against the rule is not checked.

### Hole 14
- Rule: A git call's argument list must not grow with the repo (shared-savings-every-surface, ruling 1c).
- Where: lint/check_git_arg_lists.py
- Class: ABC, harm low
- Evidence: Only the parent runs it (.github/workflows/checks.yml:515); no strict row. lint/check_git_arg_lists.py:25 reads only hooks, lint, merge, janitor and bin, skips tests (:152), and its docstring says a list built in a name is not read. Whether the ruling binds children is unknown.
- Breach that passes today: A child scripts/x.py running ['git','log',*heads].
- Smallest mend: Add a strict row with --root <child> that reads every tracked Python file.
- Refuter: UNSURE. No strict row, and lint/check_git_arg_lists.py reads only hooks, lint, merge, janitor and bin. Ruling 1c (docs/decisions/shared-savings-every-surface.md) describes a check in claude-settings CI, caused by the parent's own search tool. No text binds or frees child code.
- Hits in our repos: none (grep of child .py for log/rev-list with a spread or added list)

### Hole 24
- Rule: A record in the plans folder carries a Refuter line.
- Where: lint/check_plan_refuter.py; decision plan-needs-refuter
- Class: AB, harm low
- Evidence: Only the parent runs it (checks.yml:339); the probes never name it. It judges only files a range adds that sit directly in the plans home (decision, section The check).
- Breach that passes today: A child's docs/plans/x.md has no Refuter line.
- Smallest mend: Run it over the child's plans home in strict, or state in the record that it binds claude-settings only.
- Refuter: UNSURE. Only the parent runs lint/check_plan_refuter.py (checks.yml:339). No strict row or action. Class A is refuted: decision plan-needs-refuter says records already on main are not judged. The record does not say whether it binds children, and its ruling is the coordinator's. Guard refuter-line-unread checks a written line, not a missing one.
- Hits in our repos: Plans with no line, exempt if old: home docs/plans/plan-automations.md; mailaudit docs/plans/cloud-sessions.md.

### Hole 77
- Rule: A design is landed in a record or declared abandoned, and no capability is left unreachable (rule building-land-design-or-abandon).
- Where: hand:design-records
- Class: HA, harm low
- Evidence: skills/compliance-check/probes.md:53 reads designs in docs/ or plans/ only; no row asks whether each built capability can be reached.
- Breach that passes today: A finished screen with no route or menu entry.
- Smallest mend: Add the unreachable-capability question to the row.
- Refuter: UNSURE. hand:design-records (probes.md:53) asks only about designs, and no row asks if a capability is reachable. That sentence defines what counts as built, which is a session claim more than a rule on tracked files.
- Hits in our repos: not searched

## Found by the critic, not yet refuted

### Critic 1
- Rule: Every owner repo runs the same kinds of checks, judged by the same outcomes (owner, 2026-10-30).
- Where: decision same-check-kinds; lint/compliance_probes.py CI_SHARED_CHECKS
- Class: A, harm high
- Evidence: lint/compliance_probes.py:4182 asks a child for four shared checks only (ste-lint, claude-md-cites, zizmor, code-check). The decision was in no list.
- Breach that passes today: A child has tests but no time-pin, zero-case or cost-pin check of any kind, and shared-checks still passes.
- Smallest mend: Give each parent check kind a child row or a written reason, as in the structural fix.

### Critic 2
- Rule: Secrets (tokens, keys, passwords, certificates) stay out of every repo.
- Where: decision public-paths-no-scrub; lint/layout.json privacy-stance
- Class: A, harm high
- Evidence: docs/decisions/public-paths-no-scrub.md:17 states it for every repo. No strict group or hand row reads a child tree for a secret. hooks/guard_env.py:63 names_secret_file is used by guards and the janitor, not by strict. GitHub push protection on a child is unmeasured.
- Breach that passes today: A tracked .env, AuthKey.p8 or private-key block passes strict.
- Smallest mend: Add a strict row that fails a tracked file that names_secret_file matches or that holds a private-key header.

### Critic 3
- Rule: A public repo avoids a self-hosted runner; where a record allows one, fork pull requests need approval.
- Where: skills/ci-hygiene/SKILL.md section 'Public repos' (line 399); decision mac-runner-try
- Class: A, harm high
- Evidence: The bullet sits outside 'Audit a repo', so it has no hand marker, and compliance_probes.py and probes.md never say self-hosted. actions/zizmor/run.sh runs zizmor with no persona flag; I believe its self-hosted audit needs the auditor persona (not verified).
- Breach that passes today: A public child with `runs-on: [self-hosted, macOS]` on pull_request.
- Smallest mend: Add an audit item with a hand marker, or a ci item that reads runs-on of every job against the repo's visibility.

### Critic 4
- Rule: An unfixable flaky test is deleted, never given a retry (test-practices P6, every test and CI run).
- Where: decision test-practices P6
- Class: A, harm medium
- Evidence: docs/decisions/test-practices.md:39-43. lint/find_time_pinned.py holds no 'retry' or 'retries', and no probe or hand row asks. The sleep item covers P5 and reset point 2 only.
- Breach that passes today: playwright.config.ts with `retries: 2`, or `xcodebuild test -retry-tests-on-failure`.
- Smallest mend: Add a whole-tree read of test configs and test commands for retry settings.

### Critic 5
- Rule: The all-jobs-passed job uses the shared action at @stable with toJSON(needs), sets `workflow:`, and holds always().
- Where: lint/all_jobs_passed_rules.py child_problems; hand:ci-rollup-job, ci-rollup-needs
- Class: AH, harm medium
- Evidence: A child checker exists (lint/all_jobs_passed_rules.py:554). Strict never calls it. It runs in child CI only through the action's `workflow` input: actions/all-jobs-passed/wiring.sh:7 skips when that is empty. The hand rows ask for needs and always(), not the action, its ref or its inputs.
- Breach that passes today: A hand-written rollup `run: echo ok`, or the shared action with no `workflow:` input, so nothing checks its wiring by code.
- Smallest mend: Call child_problems from probe_ci on the child's rollup workflow and require the `workflow` input.

### Critic 6
- Rule: A child takes every claude-settings action at @stable, never a commit, tag or branch (ruling 68b).
- Where: decision all-jobs-passed-pins-stable; lag 'pinned commit'; ci 'shared-checks'
- Class: ABC, harm medium
- Evidence: lint/compliance_probes.py:4495 makes lag skip every `uses:` line. lag also matches 40-hex only. ci shared-checks judges four actions only (line 4182).
- Breach that passes today: `uses: swlshiv/claude-settings/actions/pages@main` or `actions/playwright-setup@<40-hex>`.
- Smallest mend: In ci, fail any claude-settings `uses:` whose ref is not stable, unless it carries a granted pin comment.

### Critic 7
- Rule: Each test run writes temp files in its own run folder, removes it, and a test in each repo proves the sweep.
- Where: decision test-temp-standard
- Class: A, harm medium
- Evidence: docs/decisions/test-temp-standard.md:5-12 binds each repo, after a full disk in degen. It says no hook enforces it. No probe or hand row names it.
- Breach that passes today: A child test calls tempfile.mkdtemp() in the system temp folder and never removes it.
- Smallest mend: Add a hand row that quotes the child's run-folder helper and its sweep test.

### Critic 8
- Rule: A repo with a plain-English map keeps it true to the code.
- Where: rule tokens-read-map-first (mechanism 'Map check'); skill plain-english-map
- Class: A, harm medium
- Evidence: lint/rule_mechanisms.json:394 gives the rule a CI mechanism. compliance_probes.py never reads map.config.json, actions/ holds no map action, and probes.md has no row. The skip filed it as session token use.
- Breach that passes today: A child has docs/map/ and no CI step that runs map-check.mjs; its map names deleted files.
- Smallest mend: Add a strict row: a tracked map.config.json means map-check passes over the child tree.

### Critic 9
- Rule: A browser script launches Chromium with --use-mock-keychain and --password-store=basic.
- Where: decision render-browser-no-keychain; guard browser-keychain
- Class: AB, harm medium
- Evidence: hooks/guard.py:2753 judges only what a write adds: 'a launch the file already holds passes'. No strict row reads the child's scripts.
- Breach that passes today: A tracked tools/render.mjs with a bare `chromium.launch()`.
- Smallest mend: Run hooks/guard_browser.py's launch scanner over every tracked script of the child.

### Critic 10
- Rule: A simulator boots only through sim-test, and no repo creates one on the Mac.
- Where: decision sim-test-is-the-one-boot-path; skills/ios-apps/SKILL.md:92,99
- Class: A, harm medium
- Evidence: docs/decisions/sim-test-is-the-one-boot-path.md:5. The enforcing rules are guards on a session's commands. probe_ios has no boot item.
- Breach that passes today: A child Makefile target `run-sim:` that calls `xcrun simctl boot`, which `make run-sim` hides from the guard.
- Smallest mend: Add an ios item that reads the Makefile and scripts for simctl boot or create and Simulator.app opens, outside GitHub runner jobs.

### Critic 11
- Rule: No script stops servers or processes by name across the machine (shared-trees-no-machine-wide-kill).
- Where: guard machine-wide-kill; skipped as a session-command guard
- Class: A, harm medium
- Evidence: hooks/guard_kill.py:61 kill_hit judges command tokens. I found no read of a script's body, and strict has no row. A tracked script is a child file the rule can apply to.
- Breach that passes today: A child scripts/dev.sh that runs `pkill -f vite`, then is started as `./scripts/dev.sh`.
- Smallest mend: Run kill_hit over each command line of the child's scripts, Makefile and package.json.

### Critic 12
- Rule: No tracked file holds git conflict markers.
- Where: decision commit-refuses-conflict-markers; skipped as a session-command guard
- Class: A, harm low
- Evidence: docs/decisions/commit-refuses-conflict-markers.md: the guard reads added lines at commit and push only. No strict row.
- Breach that passes today: A merged README or config that still holds `<<<<<<< HEAD`, `=======`, `>>>>>>>`.
- Smallest mend: Add a strict row that greps tracked files for the full marker triplet.

### Critic 13
- Rule: A repo that lints Markdown gives every published number and path a checked reader.
- Where: rule verification-checked-reader-for-numbers; actions/readme-links
- Class: A, harm low
- Evidence: The rule was in none of the lists. lint/rule_mechanisms.json:331 marks it unmechanized, and it has no hand row.
- Breach that passes today: A child README says '42 tests run in 3 minutes' with nothing that reads either number.
- Smallest mend: Add a hand row for it.

### Critic 14
- Rule: Take the newest version that passes its checks, and record why any dependency is pinned older.
- Where: rule verification-newest-that-passes
- Class: A, harm low
- Evidence: The rule was in none of the lists (lint/rule_mechanisms.json:325, unmechanized). The tool-pins and newest-Python items cover tools and Python only.
- Breach that passes today: A package.json or requirements.txt holds a two-year-old pin with no reason.
- Smallest mend: Add a hand row that quotes each pin's reason.

### Critic 15
- Rule: A delete in a script names an absolute or quoted-variable path and never follows a cd, and a git write keeps its output.
- Where: rules shared-trees-delete-names-absolute-path, git-never-discard-output (guards rm-after-cd, silent-write)
- Class: A, harm low
- Evidence: Skipped as guards on a session's commands. Strict reads no child script for either shape. Whether these rules bind scripts is a judgment.
- Breach that passes today: A child script with `cd "$OUT" && rm -rf *` or `git push -q >/dev/null 2>&1`.
- Smallest mend: Run the two guard readers over the child's scripts, or record why scripts are exempt.

### Critic 16
- Rule: A child's rule text reads one way and explains no rule in a paragraph, and each of its guards has a record that names the mistake.
- Where: rules speak-rule-reads-one-way, speak-never-explain-in-paragraph, building-guard-needs-mistake-or-grant
- Class: A, harm low
- Evidence: All three were in no list. lint/rule_mechanisms.json marks each judgment, and probes.md has no hand row for them.
- Breach that passes today: A child CLAUDE.md explains one rule in a ten-line paragraph.
- Smallest mend: Add one hand row over the child's rule files and guard records.

## Called covered, and not

- 'No claude-settings action or file fetched at a fixed commit: lag pinned commit' is false for actions: lint/compliance_probes.py:4495 skips every `uses:` line.
- 'Excel repos use the shared hidden-starts and excel-checks actions' is half false: actions/hidden-starts does not exist, so compliance_probes.py (probe_excel, EXCEL_ACTIONS line 1816) can only print unknown. Nothing checks hidden starts, and an Excel child can never pass strict.
- 'iOS ... Duo standard items: ios probe' is false: probe_ios has no Duo item. Only lag 'Duo poses' (line 4695) reads the device list.
- Skip 'all-jobs-passed is opt-in; its rules are in hand:ci-rollup-*' is wrong: strict requires a rollup, and the hand rows do not ask for the shared action, @stable or `workflow:`.
- Skip 'commit-refuses-conflict-markers is a session-command guard' is wrong: markers are a state of the tree.
- Skip 'kill only yours, delete by absolute path, keep git write output are session guards' is too wide: a child's tracked script can hold each shape.
- Skip 'tokens-read-map-first is session token use' misses its child half: a current map, with a CI mechanism 'Map check' that strict never asks for.

## The structural fix the critic proposes

Add one table (lint/child_reach.json) and one claude-settings CI check that fails on any source with no entry, or a stale one. It reads: rule anchors in rule_mechanisms.json, lint/check_*.py and find_*.py, actions/*/action.yml, guard rule ids, and a new `Child:` line in each decision record. An entry is a strict row that exists (`group: item` or `hand:id`) or `none: <reason>`; "session act" is no reason when the thing can sit in a tracked file. A code row calls the parent check's own function over the child's whole tracked tree, in every file kind the rule covers, never on added lines or a rewrite. The child case reruns the parent check's table of breach spellings, so a spelling added once counts in both places (class C). Strict prints the count of `none` and hand entries, so a pass never reads as full code coverage. Basis: export named 550ea14e8d0, greps and bounded reads, nothing run; not all 341 decisions were read. The scratchpad-owner guard refused one read-only grep whose quoted pattern held a delete command (likely false alarm); I reran it without that text.

## Refuted, so left out

- 13 A list cut for a reader goes through one helper and ends with its total (cut-lists-end-with-total).: Not a child rule. docs/decisions/cut-lists-end-with-total.md rules on one claude-settings helper (Home: hooks/cut_list.py, lint/check_cut_lists.py) and on claude-settings' old places. No line in CLAUDE.md, compliance-check or ci-hygiene binds a child to it.
- 23 Each decision record declares a Kind line (build with Plan, or process with Home).: An old record with no Kind line is not a breach: docs/decisions/rulings-declare-kind.md:14 says old records are not checked or rewritten until touched. A new record in any session is refused by the Write judge (same record :30; hooks/prose_judge.py:66, wired at settings.json:354).
- 25 A test stand-in accepts every call the product makes to the function it replaces.: Not a child rule. docs/decisions/standins-accept-callers-keywords.md is an early-detection guard for a claude-settings merge.py incident, and no rule text binds a child. A child's bad stand-in raises TypeError in its own full test run, so it does not pass in silence.
- 26 A commit that adds a test carries a Red-run trailer (test seen red first).: The rule is about commits, not tracked files. New commits are judged by code in every repo's session: the push guard red-run rule (hooks/guard_merge.py:1720 _red_run_found; lint/check_red_run.py docstring covers repos without the file). hand:tests-first also reads the last 40 commits. Old history ca
- 27 No merge or branch silently drops or reverts earlier work.: merge/merge.py:782 undo_check runs lint/check_silent_undo.py on every merge through the merge tool, in any repo (merge/merge_confirm.py:20, :115, :248). So a child with no silent-undo action still gets the code check on a new drop. Old history is hand:silent-undo (probes.md:45).
- 31 A repo's own accent colour matches its entry in the shared colour registry.: Not a child breach. docs/design/repo-colours.json 'about' says a repo with its own brand colour keeps it, and the child's extras colour wins over the registry. A drift means the registry is stale, and only claude-settings has that file (lint/repo_colour.py docstring, about lines 25-30).
- 47 Each decision record holds a valid Kind line.: Same as 23: the ruling exempts old records (docs/decisions/rulings-declare-kind.md:14).
- 48 No record stays pending on the default branch.: The rule bites only where stamp.json has numbered kinds. The merge tool claims those at merge (merge/merge.py:9-14, merge/merge_records.py:13). With kinds [] nothing is pending by rule (actions/stamp/stamp.mjs:1116-1118), and claude-settings main itself keeps 13 'id: pending' records. degen, the one
- 50 A record and the rule units that cite it change together.: The rule binds a change, not a tree. Each PR is judged by code through actions/claude-md-cites (aligned), and all four clones call it. A tree at main's tip cannot show whether a PR body cleared a record. Partial hand cover for stale CLAUDE.md lines: hand:readme-serves-person (probes.md:28).
- 54 No destructive git (rule shared-trees-no-destructive-git).: This is a rule about how a session acts in a shared tree. Its guard shared-tree (lint/rule_mechanisms.json:161) reaches every child session by itself (arrives.md). No record I read applies it to a tracked script. Caveat: the guard reads the command, not a script's content. In 'also', the cite rule i
- 69 No item is dropped without saying so (rule building-never-drop-item-silently).: building-never-drop-item-silently is a judgment rule on a session's work (lint/rule_mechanisms.json:420). check_cut_lists.py enforces decision cut-lists-end-with-total, whose one home is hooks/cut_list.py, a file only claude-settings has. No record asks a child tool to do this.
- 85 Screens follow the house UX rules, such as one label once per screen.: A hand row covers it. skills/compliance-check/probes.md:99-100 says to apply docs/design/checklist.md to each route at each size and theme and to put the result in the `screen-checks` reading; row :49 (hand:screen-checks) says the same. The checklist holds ux-label-once with label_once.py. So it is 
