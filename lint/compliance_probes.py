#!/usr/bin/env python3
"""The compliance-check probes that need code: folder shape, screen readiness and lane caps.

    python3 lint/compliance_probes.py layout  <child root>
    python3 lint/compliance_probes.py design  <child root>
    python3 lint/compliance_probes.py lanecap <child root>
    python3 lint/compliance_probes.py playwright <child root>
    python3 lint/compliance_probes.py ios <child root>
    python3 lint/compliance_probes.py excel <child root>
    python3 lint/compliance_probes.py words <child root>
    python3 lint/compliance_probes.py supersede <child root>
    python3 lint/compliance_probes.py slugs <child root>
    python3 lint/compliance_probes.py restates <child root>
    python3 lint/compliance_probes.py aligned <child root>
    python3 lint/compliance_probes.py lines <child root> [--base <ref>]
    python3 lint/compliance_probes.py hooks <child root>
    python3 lint/compliance_probes.py facts <child root>
    python3 lint/compliance_probes.py hookpaths <child root>
    python3 lint/compliance_probes.py ci <child root>
    python3 lint/compliance_probes.py test-pick <child root>
    python3 lint/compliance_probes.py lag <child root>
    python3 lint/compliance_probes.py fixed-wait <child root>
    python3 lint/compliance_probes.py stale-cites <child root>
    python3 lint/compliance_probes.py artifacts <child root>
    python3 lint/compliance_probes.py lists <child root>
    python3 lint/compliance_probes.py secrets <child root>
    python3 lint/compliance_probes.py scripts <child root>
    python3 lint/compliance_probes.py markers <child root>
    python3 lint/compliance_probes.py map <child root>
    python3 lint/compliance_probes.py tool-versions <child root>
    python3 lint/compliance_probes.py suites <child root>
    python3 lint/compliance_probes.py scorecard <child root> < group-lines
    python3 lint/compliance_probes.py lifts <child root>
    python3 lint/compliance_probes.py start-hooks <child root>
    python3 lint/compliance_probes.py strict <child root>
    python3 lint/compliance_probes.py parent <claude-settings root>

Each group reads only: tracked files (`git ls-files`), and the files it names. One line per item,
then one verdict line. Exit 0: in shape, not rolled out, or n/a. Exit 1: a gap. Exit 2: the probe
cannot run, so the group is unknown.

`<group> <child root> --report-only` prints the same lines, then turns a gap or an unknown into one
`::warning::` line of a CI run and exits 0. A usage error still exits 2.

`slugs|hookpaths <child root> --merge-check` is the child CI run of the claude-md-cites action. It exits 1 on a
long record or note name the change brings in (slugs) and on a relative hook path (hookpaths). Every other gap
and every unknown is a warning, exit 0.

layout: lint/layout.json through lint/layout.py, plus the child's extras file. It names each
  folder that is neither a layout kind nor an extra, and each core kind the child lacks. A child
  with no extras file, or none marked "rolled-out": true, is "not rolled out": it exits 0, and
  lists the same findings as a preview.
  It also names each file that holds many records, one item each: a tracked `<record folder>.md` that is no layout
  kind, and a .md file in a record folder with two or more level-one headings outside front matter, fenced code, HTML
  comments and `<pre>` blocks. It compares file names in lower case. It reads the
  child's `shared-resources` key with layout.shared_resources: an entry that function refuses is one item, and so is
  a `holds` path that the owner repo does not track. `holds` is judged only where the child is the entry's owner:
  a path in another repo is not judged. With entries and no GitHub origin, whether the child is the owner cannot be
  told, so they are unknown. In a child that is not rolled out these are preview lines too, with no grade: `strict`
  counts them in its one miss for the roll-out.
design: screen readiness against docs/design/. The shoot config names the screens, sizes and themes. The
  shared `bin/shoot` is the screenshot command, and a config it would refuse is a gap. A root
  `.claude/screens-ios.json`, the iPhone picture list, is a gap when `bin/screen-check` would refuse it. One token
  file: a `tokens.*` file (the layout's tokens path is one), tests and generated files aside. ui copy:
  ste_lint reads the text of every app screen file (lint/ui_suffixes.py screen_files). Each item has its own grade.
  It reads the strings a text sink takes in plain .js and .ts, and grades a gap for each app screen file that an
  exclude, a .ste setting or a ste-disable mark hides. An own command that takes the picture itself beside the shoot
  config is partial. An own copy of a tool in bin/, by its base name, is a gap; a renamed copy passes.
lanecap: a guessed lane cap in a brief or a plan (rule parallelism-no-guessed-lane-cap). A line that
  cites its owner or ruling source, "(owner, ...)" or "owner ... <date>", passes. A cap inside a pair
  of quotes is cited, and passes. With no hit, a brief or plan file that cannot be read makes the group unknown.
playwright: a Playwright install that also runs apt (`--with-deps`, `install-deps`) in a workflow, an
  action, a Makefile, a shell script, a Dockerfile, a justfile, a Taskfile, a dev container file or a
  package.json script. The runner image already has Chromium's libraries, and that apt step once
  timed a job out on a slow mirror. The shared actions/playwright-setup runs no apt for Chromium.
  WebKit and Firefox opt in through its `system-deps` input, which this probe does not flag.
  Comments do not count. With no hit, a file it reads that cannot be read makes the group unknown; a file under
  .devcontainer that is not text is skipped.
ios: drift from the iOS standard of skills/ios-apps, one item per line: the make targets, the ship
  path, the project file, the Kit package, Swift 6, the CI runner, the CI checks, slow tests (one gap line
  per workflow, for each job that runs UI tests and can start on a push, a queue run or a pull request with no
  label; a run by hand, on a schedule or behind a named label passes), test diagnostics (each `xcodebuild test` run in a workflow, the Makefile, an action
  file or a shell script sets `-collect-test-diagnostics never`), account IDs in the repo, and `ui wait` (each tracked
  UIWait.swift of an app with UI tests equals the skill's template but for line ends; it warns and never grades a miss), and
  `github route` (a label or hand job runs slow tests or pictures on a GitHub Mac; it warns too). A repo with no
  iOS app is n/a. Comments do not count. An item that a file which cannot be read could change is unknown, and so is
  one that turns on an `if:`, a command or a Make variable that cannot be resolved. The CI checks of a private repo
  with `merge.requiredChecks` "none" and no pull_request workflow are a known gap that waits for compliance.
  The `ci` group reads the same one fact: whether any tracked workflow has a pull_request trigger.
  For both, a workflow whose only pull_request trigger is a named label (label_only) has none.
excel: a repo with a tracked workbook or VBA file, one item per line: its declared kind (`excel` in
  .claude/layout-extras.json) and its use of the shared hidden-starts and excel-checks actions in a workflow. An
  action that is not in this checkout's actions/ folder yet, or a file that cannot be read, is unknown, never pass.
  A repo with no Excel or VBA file is n/a. So is a repo of another declared kind with no VBA export and no
  workbook that can hold macros. Comments do not count.
words: each retired word in a checked repo, one item per line: `  <word>: <file>:<line> <detail>`, with `-` for
  the line of a path hit. The word list is read live from lint/check_glossary.py and the GLOSSARY.md beside
  it: its path, identifier, rule anchor, record slug and hook message reads, run on what the child's change
  adds against the merge base with its origin/main (the paths and lines its commits, work tree and untracked
  files add, as lint/check_glossary.py reads them); the whole tracked tree when it has no origin/main or no
  merge base. A backticked slug in Markdown that names a tracked record (`<slug>.md` in a record folder or the notes
  folder of the layout) is no item; the record's own new path still is. The probe holds no list. A glossary that cannot be read, or has no rows, or a file that does not
  parse, makes the group unknown. It prints the claude-settings commit whose glossary it read. A term of
  the child's own GLOSSARY.md, at its root, spans a retired word, as a claude-settings term does. A child
  term that repeats a claude-settings term, or is the retired word itself, does not. It is an item at its
  GLOSSARY.md line, unless the word is tagged (this sense). An unreadable child GLOSSARY.md makes the group unknown. After WORDS_DEADLINE
  The retired names (the glossary's `## Retired names` table) are read over the whole tree too, in code and rule
  files, with no base and under strict, which counts each one. After WORDS_DEADLINE
  seconds the group is `unknown - stopped at <file>, N of M read`. That limit is a bandaid for file shapes
  the read is not yet fast on.
supersede: text in the child that departs from a shared rule and names no known exemption. It reads the files that
  restates reads: the tracked `CLAUDE.md` files (any folder), the root `AGENTS.md`, `.claude/**/*.md` and the rest of
  rule_scope. Markdown only, a paragraph or list
  item at a time (wrapped lines joined; a heading and a table row are each a unit of their own; a fenced code block
  is never read), and a file reached twice is read once. Departure wording, in one sentence, is a cue ("overrides",
  "overriding", "overrode", "instead of", "unlike", "do/does not apply") beside a shared rule (global, shared or
  parent, then a rule noun within three words, or "claude-settings"), or "never/not/isn't/aren't inherited" beside a
  rule word (rule, ruling, designation, tier, claude-settings, CLAUDE.md). Technical prose ("overrides the parent
  method") has none. A paragraph or list item passes when it says "known exemption(s)" and names `rule:<id>` with
  <id> a live claude-settings anchor; a bare `rule:<id>` never passes it. Items, each at the first line of its
  paragraph or list item: `departs, no exemption`; `unknown exemption rule:<id>` (the id is no live anchor, or none
  is named, shown as `?`; with no id it counts only beside departure wording; a departure with such an exemption gets
  this item alone); `redefines rule:<id>` (a child `<!-- rule:<id> -->` anchor that is a live claude-settings
  anchor). N in the verdict counts the flagged items, not the pass lines. The live anchors come from
  `rule_audit.claude_md_anchors(rule_text())`, and the probe holds no list. A root whose own rule files are all
  there and hold at least NA_SHARE of the live anchors is claude-settings: n/a. An unreadable rule text, no anchor,
  an unreadable child file, or a code fence still open at the end of a file makes the group unknown. Not read: a
  conflict with no departure wording, a departure split over two sentences, hook and code text (it needs a
  parser), and which rule an exemption id belongs to (any live id passes; "no known exemption" reads as one).
slugs: each tracked record or note file in the child's own record and notes folders (the layout's) with a slug
  over 32 characters is one item line, whether main already holds it or a change adds it. No origin/main makes the
  group unknown. It calls lint/check_record_slugs.py. The old notes file takes deletes only: each line it holds at
  HEAD and did not hold in the commit that brought the first one-file note (first parent of origin/main, else of
  HEAD) is one item line. A moved or deleted line is none. No old notes file, or no note file ever, has none. A
  shallow clone, or a git read of that history that fails, is unknown. With no record file, no note file and no
  item the group is n/a. A run that judges one change takes `--merge-check` or `--report-only`, so an old name fails no
  pull request.
restates: a unit of the child's rule Markdown that copies the text of a claude-settings record (decision
  child-cites-not-copies). It reads the units of supersede's files, plus every docs/rules file, each
  rule_audit.RULE_FILES entry and the layout's rules folder, and the records of the decisions folder of this
  script's own checkout, never the child's. A layout that cannot be read makes the group unknown. Before it compares, it drops headings, `Kind:`, `Plan:`
  and `Home:` lines, HTML comments, code spans, numbers and time zones, on both sides. Quoted text is read: a
  copy in quotes is a copy. A unit is refused when its runs of SHARED_RUN or more words that a record also holds
  cover at least SHARED_MIN of its words and at least RESTATES_SHARE of them. A unit with under SHARED_MIN
  shared words passes, a record citation included. An item names the file, the line and the record, and the
  remedy; it never prints record text. An unreadable records folder or no record makes the group unknown. A
  claude-settings checkout is n/a.
aligned: a record and the rule sentences that cite it change together in a pull request (decision
  child-cites-not-copies). Env: BASE_SHA, the PR's base; HEAD_SHA, its head, which is `HEAD` when unset; and
  PR_BODY, its description, which is the `pull_request.body` of the JSON file GITHUB_EVENT_PATH names when
  unset. It reads one `git diff --unified=0 BASE_SHA...HEAD_SHA` and the files on disk: the files of restates, and the
  records of the child's own decisions folder (layout.candidates). A unit is one sentence: from the end of the
  previous `<!-- rule:X -->` anchor, or the paragraph's start, to its own anchor. A sentence cites a record by its
  slug alone in a code span, or by the anchor its Home line names, at base or at head (a deleted record is still
  cited). A sentence changed when a diff line touches it and its text, whitespace aside, is not a sentence of
  that file's base side, which the diff's hunks rebuild from the head file: an edit to a sibling on the same
  line, or a move with the text kept, is no change. When a record file changes, each citing sentence needs a change of its own; when
  a citing sentence changes, its record needs to be in the diff. A PR body line `Rules checked: <record> — no
  change` clears one record. An item names the record, the file and the sentence's first line. A missing
  BASE_SHA, or a diff, folder or file that cannot be read, makes the group unknown. The body is read only when
  a gap is found. A gap with no body to read (no PR_BODY, no readable event file with a pull request) makes the
  group unknown, never a refusal or a clear. A body that is present and empty clears nothing. The walk skips
  vendor and tool folders (ALIGNED_SKIP). It makes no other git call and writes no file.
hooks: the clone's settings.json `.hooks` against the live settings.json `.hooks`, with `SessionStart`
  dropped on both sides, since a cloud install rewrites it. The live file is the one install.sh writes:
  `$CLAUDE_CONFIG_DIR/settings.json` when that variable is set and not empty, else `~/.claude/settings.json`.
  Both sides print as key-sorted JSON, so key order is no difference. A difference prints as a unified diff,
  each line indented two spaces, the clone as `clone` (`-`) and the live file as `live` (`+`). A clone with
  no settings.json is n/a. The group is unknown when the live file is missing, or when the live or clone
  file cannot be read, is not UTF-8, is not JSON, is not a JSON object, or has a `hooks` that is not an
  object. A file with no `hooks` key compares as empty hooks. For in shape and out, the first line after
  the verdict is `  trusts: clone (<root>/settings.json); live (<live>) is the copy checked`, where <live> is
  `~/.claude/settings.json` or `<dir>/settings.json`, the file read: the clone is the trusted side, since
  install.sh writes the live file from it.
facts: a decision record's `Facts:` line against live values. The line sits directly under the record's `State:`
  line. Its claims, split by `;`, take two forms only: `pr <N> open|merged` and `ref <name> present|absent`. A
  record with no `Facts:` line is never read, and the group never reads `State:` prose. A claim that is false, a
  form the group does not read (a count, a typo), an empty claim, a second `Facts:` line, a `Facts:` line with no
  `State:` line directly above it, a line after a `Facts:` line that is not blank, or a line outside a code fence
  that reads like a Facts line in another dress (a list or quote mark, emphasis, `Fact:`, a full-width colon) is
  one item, `  <claim>: <file>:<line> <live value>`. A pull request closed without a
  merge reads as `closed`, so a claim of open or merged is a gap. Live values come from one function: the
  GitHub REST API, with GITHUB_TOKEN or GH_TOKEN, for the repo in FACTS_REPO, else GITHUB_REPOSITORY. Env
  FACTS_FIXTURE names a JSON file of "pr:<N>" and "ref:<name>" keys instead, for tests. No token, no repo, an
  HTTP or JSON error, a timeout, or a key the fixture lacks makes the group unknown, never in shape. It writes
  no file and starts no process.
hookpaths: a hook command of the child's tracked .claude/settings.json whose program is a tracked repo file
  named by a relative path, which fails from any other current folder. Every event is read. The program is the
  command word when it holds a `/`, or the script operand of an interpreter or of `source`. A word that starts
  with `/`, `~`, `$` or a backtick passes, and a bare command word is a PATH lookup. After a relative `cd`, the
  path is joined to it; after any other `cd`, later relative paths pass. `sh -c`, `eval` and `env -S` text is
  read as one more command. One item per hook and script, with the event and the script, never the command.
  An item names the run-hook.sh of skill compliance-check, which runs the script of the checkout that the
  current folder is in.
  No tracked file, or no `hooks`, is in shape. A file that cannot be read or has another shape, or a command
  with an open quote, is unknown. Not read: a launcher such as `uv run` or `npx`, `$(...)` inside a word,
  a shell option that takes a value (`bash -o pipefail x.sh`), `perl`, `$PWD/x`, a `cd` in a subshell (it counts for
  the rest of the command), `.claude/settings.local.json` and PowerShell quoting.
start-hooks: a SessionStart hook of the child's tracked .claude/settings.json (or settings.local.json) that
  installs or sets up beside `session-setup` while no decision record names its script (decision
  worktree-setup-is-per-repo). A warning group (decision strict-run). A hook that only reads or prints passes: each
  shell command of it is in NOTICE_WORDS or a git read and writes no file, and each call of a Python script is in
  NOTICE_CALLS, a git read, or a bare call of its own function. A record is a tracked .md in a `decisions/` folder that holds the script's file name. A
  setup command written in the settings has no name, so it is a gap. A script in another language is unknown. Not
  read: a script that a script runs (that run is setup), and a record that names the script for another reason
  passes it.
ci: a child's CI against skill ci-hygiene, from tracked files: each workflow under .github/workflows that holds an
  all-jobs-passed job, and only the jobs that job needs (their own needs are followed), for the first three items. Readers and the `if:`
  evaluator come from lint/all_jobs_passed_rules.py. An output of a step whose `if:` is false for the event, or of
  a job that does not run, is empty. The outputs of a step that uses QUEUE_SCOPE_USES come from running this
  checkout's actions/queue-scope/queue-scope.sh, on a draft with and without a merge queue. Every other output, one
  of a child's own script too, is guessed, and an `if:` whose answer changes with those values is unread. One more is
  known, on merge_group: the output that an earlier step's script writes once, with `echo "n=${VAR}" >>
  "$GITHUB_OUTPUT"` after plain commands only, from an `env:` value that is a test, which is judged there. Each later
  line writes a fixed text under another name, or only tests and prints. Six items. pull-request: `on: pull_request` types hold opened, synchronize, reopened and
  ready_for_review; with no pull_request trigger, a child that declares `visibility` private in
  .claude/layout-extras.json and `merge.requiredChecks` "none" is a known gap that waits for compliance.
  draft-skip: the concurrency group holds the draft state, and no heavy needed job runs on a draft. Off a Mac, a step
  whose name the merge tool reads in that job from `merge.readyChecks` is left out, only where it reads (ready_step_names:
  the Host.READY_FLOW workflow, no matrix job, no DRAFT_READY_NOT_READ row). A job that runs
  on a draft is light when each step of it that runs on a draft is a CI_LIGHT_USES, QUEUE_SCOPE_USES or
  CI_DRAFT_LIGHT_USES (a shared lint or a setup, only in a job whose `runs-on:` is a non-empty one-line literal, a scalar or a flow
  list, with no `${{`, no `macos` in any letter case and no `xcode-N` or `xcode-latest` label) action or a detect step: a step
  whose id the job's `outputs:` reads, in a job not on macOS whose outputs an `if:` or `runs-on:` reads, with a
  `run:` script that has no cpu_heavy_hits hit and only known light commands: a CI_LIGHT_COMMANDS word, or `bash` or
  `python3` with a script under .github/scripts/ (trusted, not read), beside the shell words if, then, elif, else, fi,
  for, while, until, do, done, `!`, braces and parentheses. Any other command (`exit`, `case`, `[[`), a `shell:`
  that is not bash or sh, and a script not read in full (a folded `>` script, a value over several lines, an open
  quote) leave the step unexcused. A `uses:` step is excused only by the three lists above. A step is heavy when its `run:` script tests or builds: a hit of the CPU brake's cpu_heavy_hits that
  CI_NOT_HEAVY does not match. Off a Mac, a `run:` step is also light when ci_run_weight resolves each of its commands,
  through the tracked Makefile and package.json, to CI_LIGHT_LINTERS, CI_LIGHT_SHELL or a package install
  (ci_install); one resolved to a test or a build is heavy. Off a Mac, a step not shown to be heavy is also light in a
  job that .github/stamp.json lists in merge.lintJobs, and a `run:` step is when the committed, fresh `pass` hand reading
  of ci-heavy-on-draft quotes each line of its script, blank and comment lines aside (ci_hand_quotes). A list without
  the job `checks` is unknown, as the merge tool refuses it. A linter's config and plugins are not read. A `startsWith(github.head_ref, ...)` in an `if:` is tried
  as true and as false. A job is a gap when such a step runs, or when it is on macOS and another step that
  runs has a `run:` script or an action not in that list. Another `run:` step (a lint, an install, an unsure
  command), another unknown action, a reusable workflow or an unread step `if:` is unknown. queue-ready (with no
  merge_group trigger, the same private child with no pull_request trigger is a known gap): a merge_group
  trigger, a rollup that runs on merge_group, no needed job that skips on merge_group unless the rollup's
  `scope-skips` names it, no step of such a job that may not run on merge_group and is not light (else unknown; a
  CI_DRAFT_LIGHT_USES action is not light there, but a CI_PROVES_NOTHING one is). No queue run starts a step for a
  push, or, with no workflow_call, one for a hand-started run or its inputs (never_queued): its outputs are empty
  there, and it passes when only evaluated places read them: an `if:`, a `strategy:` map, and an `env:`
  value of a step that no queue run starts or of a gate (env_judged). A job `outputs:` map hands a read on, so its
  readers are followed over any number of jobs. Any other `env:` read is unknown. The line names a job's first other such step, its `if:`
  and the edit. Two more steps with an unread `if:` pass: one narrowed by a scope
  output that runs when the output is empty or 'true' (`needs.J.outputs.O != 'false'`, or the WORK form of CI_WORK), one
  that a leg of a literal matrix runs, and one for a push only whose outputs nothing reads. Limit of the first: the pass
  line names J.O, and J's script is not read, so a script that answers 'false' on merge_group is not seen. And no
  diff base that is empty on merge_group: empty as a `with:` input is a gap, empty in
  env or a script is unknown, and so is a script's bare `$GITHUB_BASE_REF`, unless ci_guarded passes the step's own
  script (a step's own `env:` variable or GITHUB_BASE_REF only).
  shared-checks: a gap for each action of CI_SHARED_CHECKS that the child's files ask for and that no step which can
  run calls at `@stable`, in any tracked workflow or local action. A call counts when its job, or the job that calls
  its workflow, is in the `needs:` of all-jobs-passed, a pull request starts that workflow, the job and step run on a
  ready pull request and on merge_group, a red step fails, and no input of actions/shared-check-inputs.json narrows it.
  What cannot be read is unknown. A child whose CI waits for compliance (ci_off) is judged on `needs:`, inputs and
  `continue-on-error` alone. One whole call passes; else the faults of the call with the fewest gaps are printed.
  claude-settings is n/a.
  action-pins, checkout-creds, pipe-exit, fetch-depth: audit items 8, 9, 14 and 16 of skill ci-hygiene, over every
  tracked workflow and action.yml. pipe-exit also reads each shell script that a `run:` step calls by a path, one level
  down, and a sourced one with the step's pipefail. fetch-depth asks only that a comment in reach speaks of the history; a person judges whether it is right. Not
  seen: scripts called by scripts, make recipes, npm scripts, paths in other variables, the text of `bash -c '...'`.
  rollup, on the raw text: each all_jobs_passed_rules.child_problems line is a gap, or unknown when child_unread holds it
  or `on:` cannot be read. The shared action's step with no `workflow:` is a gap: the child's own CI would not check its
  needs:. claude-settings is n/a. Not seen: a left-out job that runs only on merge_group, and a job written as
  `name: {...}`. A literal `if: false` or a label-only job outside needs: reads unknown. A left-out job also passes when
  its key line is `name: &anchor` or `name :`, or it is named `ci-done` or `queue-deferred`. `workflow: Null` or
  `workflow: ${{ '' }}` passes, though the action then checks no needs:.
  edited-tests, over every tracked workflow: a job with a TOUCHED_TESTS_ACTION step (claude-settings: or its local
  action or draft selector) runs on a `synchronize` pull_request while a draft. The action's `profile:` is the child's
  replay profile: another or none is a gap, an expression unknown. One passing job passes. With none, an
  unread job, `if:` or `on:`, or a local reusable workflow call to such a job, is unknown, a private child that waits for compliance with no such job is a known gap, and
  the rest are gaps. No file that matches the `tests` of the child's replay profile (pick_check.profile_of) is n/a; no
  profile is unknown. Not read: `paths:` and `branches:` filters, and a local action that wraps the shared one.
  group-clash, over every tracked workflow: a gap for a job whose concurrency group is its workflow's own group, which
  makes GitHub fail the job at its start with no step and no log. `${{ github.workflow }}` reads as the workflow's
  `name:`, else its path, and a job's `${{ github.job }}` as its id. Groups compare without case. Every other
  Expressions stand in the same places when the groups hold as many, with fixed text before, between and after them
  alike. Two in one place are equal when their texts are, or when they share an operand of a top-level `||`. They are
  never equal when one is `github.run_id` alone and the other does not name it. Else they are not told. A job is a gap
  when the fixed texts and places match and every pair is equal, and passes when the fixed texts differ or a pair is
  never equal. Otherwise, or with `matrix.`, groups that could read the same are unknown. So is a group or a job list
  that cannot be read. Not read: a reusable workflow's
  groups against its caller's, and an anchor or alias.
  hang-stop (decision hang-stop), over every tracked workflow: a gap for a `timeout-minutes` on a job or a step (file
  and line), for a `run:` step whose effective shell is not a hang-shell line or whose line runs another path than
  CI_CHILD_WRAPPER, and for a job with a `run:` step and no CI_DOWNLOADS `uses:` in it. claude-settings runs
  CI_OWN_WRAPPER and needs no such `uses:`. A local action (`./` or `$/`) that a job uses is read, nested ones too:
  each composite `run:` step needs the line in its own `shell:`, a `timeout-minutes` on its step is a gap, and its
  `run:` step needs the job's CI_DOWNLOADS `uses:`. A job with an `actions/checkout` step, a `run:` step or not, is a
  gap unless git's silence stop is set for that step (ci_silence_stop). A checkout inside a local action is not read.
  A missing action file or a `uses:` expression is unknown. A time cap in a command is a gap too: a `timeout` or `gtimeout`
  with a duration other than 0 before a command, in a `run:` step (a local action's too) or in a tracked shell script that
  the step names, one level down; `--global-timeout` of a Playwright command; and `globalTimeout` in a tracked Playwright
  config. A server probe (curl that keeps nothing, `wget --spider`, nc, /dev/tcp, pg_isready, a ping) that a loop which
  sleeps tries again, or that waits in an inline loop, is no cap. In a file that
  TEST_PATH matches, only a cap on a command that tests or builds counts. Not read: caps in make recipes, npm scripts and
  Python or Node `timeout=`, scripts that scripts call, scripts named through a variable (`$GITHUB_WORKSPACE/x.sh`,
  `$GITHUB_ACTION_PATH/x.sh`), a cap held in a variable (`$TMO cmd`) and a PowerShell step. Unknown: a shell that is an
  expression or a block scalar, and a workflow or job that is not read. Exit
  1 on any gap, else 2 on any unknown. No tracked workflow is n/a. No rollup job is unknown. Not read: a base an action
  reads itself, rulesets, branch protection, a remote reusable workflow, a remote action's steps, and a local action
  that no job uses.
  scope-flag (skill ci-hygiene, steps 3, 16 and 19), in the needed jobs of a workflow that holds the rollup: a job or a
  step that runs a check, whose `if:` reads a step or job output, on a push, a `schedule` run and a `workflow_dispatch`
  run of a workflow that has that trigger. A gap when the value the scope script leaves there by default turns it off.
  ci_written_flag reads that value: only an `if` on the event's name picks its arm, and any other block is skipped, which
  leaves the value unread where the block may change one that is off. A push
  branch that sets 'false' passes and is named. A test that stays off for every value but 'false' is off by the event and
  is not judged. An output that nothing shows how to read is unknown, unless the test runs when it is empty: then the
  pass line says so. A step or job that a failed scope job turns off is a gap where the rollup does not need that job; a
  whole job that skips is none where the shared all-jobs-passed action fails on it (no `scope-skips` name).
  Not read: a script that the scope step calls, a value set through GITHUB_ENV, and `paths:` and `branches:` filters.
test-pick: how well the child picks the tests of a change. It runs skills/ci-hygiene/pick_check.py, the one home
  of that check, on the child and grades its report. It runs the child's own `select` command. Under `strict` alone,
  it adds `--every-code-file`, so each code file is judged and not only the files of recent changes. Its
  `every-code-file` line counts the files asked and is not graded; strict prints it on a pass too. A list cut at three
  is followed by the command that prints every hit. Under `strict` alone too,
  the files of the child's `test-pick: shared` exception row go in as `--also`, and their `also` lines judge the row
  (class Exceptions). Out: a
  `missing-test`, `no-rule` or `pick-miss` line. Partial: a `shared` line, or no judged change that skips a test.
  Unknown: a `stale-case` line, any other non-zero exit, a failed `select`, a hang, or no report, such as a repo
  with no profile or a stale checkout, or a line kind the probe does not know. A `whole-tree` line is shown and not
  graded. A `checked-by`, `gone` or `every-test` line is information: it is not shown and gives no miss. Each item line holds one kind: three of its
  lines and their total. pick_check.py prints them all.
lag: the setup a child repo lacks, one `  <short name>: gap - <fix>` line per item, offline (roadmap step c-lag).
  hooks/child_start.py prints it at session start. Items: the repo is not in docs/children.txt; no layout extras file, or
  none with "rolled-out": true; an iOS or screen repo with no `kind` (a screen file under docs/, artifacts/, the
  waiting-data folder or a test folder does not count); an iOS repo whose devices lack a Duo pose; no
  .github/stamp.json, or no merge key in it; `merge.requiredChecks` "none" with a test file and neither readyChecks nor
  lintSuites, or only listed steps that run no test or build (ci_heavy's read, a `make` target by its recipe; a listed
  command that cannot be read, with no test step beside it, is unknown); a tracked workflow or script that fetches a
  claude-settings file at a fixed 40-hex commit (a URL, a `ref:` or an env value; a `uses:` line is ci's); a readyChecks
  name that no step of its job has (a bare name is a step of job `checks`, as the merge tool reads it). A pinned line whose comment (on it, directly above it, or directly above its step) says
  `pin` or `at a full commit sha`, and gives a reason (`pinned: <reason>` of one word or more, or a sentence with so,
  because, until or since, in at least four words), is shown as `pinned on purpose` and is not an item. claude-settings and another
  owner's repo are n/a. No GitHub origin, or a file that cannot be read, is unknown. Not read: a pin in a .md or .json
  file, or one built from parts that are not in the file.
fixed-wait: a warning group: `strict` and `parent` print its findings and count none. Each file of the child's whole
  tree with a fixed wait, one item per file with the count per category and the first line. lint/find_time_pinned.py
  chooses the files and judges them, and the group grades what its `--check` fails on (CHECK_FAILS): a `sleep`, an
  `elapsed-assert` or a `retry`; and a `ui-wait`, a UI wait whose bound is not `UIWait.hang` (the finder's docstring
  says which waits are UI waits), which `--check` allows; and a `wait-cap` whose bound is a number the file writes
  (`own_bound`), which `--check` allows too. Another hang guard (`wait-cap`, `test-cap`) and a finding that
  `time-pinned-ok` keeps are no gap. A file it cannot read makes the group unknown unless a gap stands. A child where it reads no file is n/a.
stale-cites: a cite in a tracked .md file that no longer holds, by lint/stale_cites.py `scan_tree` at the child's HEAD,
  one `  <file> line <n>: gap - ...` line each. Counted: a line anchor past its file (STALE004), and a dead path whose
  new place is known (STALE003 <cite> moved to <path>): git renamed it there, or the one tracked file of its name holds
  like content. Not counted: a path with `...`, a new place named notes.md or README.md, a dead path with no new place, one
  whose only match is a file of its name (shown as `no such file`), a line that also names the new path or its folder, a
  dead path on a line marked `ste-disable-line STALE001` or STALE003, a cite in a code fence or a CHANGELOG, and a cite on
  a page under a dated folder, save a line anchor past a file of that page's own folder, and a cite of a file moved in
  that folder (a file there of the cite's name is its new place with no move in git only where the cite names that
  folder or holds its date, or the page is `<stem>-notes.md` for a cite of `<stem>` with any ending). n/a: no tracked .md. A git or file read that fails is unknown.
artifacts: a bare claude.ai artifact link or an unregistered `artifact:<id>` cite in a decision or a debt, by
  lint/check_artifact_cites.py `check`, one item per find. A find in a roadmap step is shown and not counted. With no
  record branch on origin the steps are said to be unknown, and the group is not. n/a: no decision, debt or step.
lists: a list or a value that two product files of the child spell, by lint/check_copied_lists.py `scan_all`, one
  `  <path> line <n>: gap - held by <home>:<line>` item each. A test, fixture, snapshot or records/ file is neither copy
  nor home, and neither is a generated file (.gitattributes, or its own first lines say so). A name of GitHub's workflow
  syntax is none, nor is the argument vector of a program. A copy-of marker or a JSON_KEPT row that no longer holds is
  not read. n/a: no tracked .py, .json or workflow file. A file that
  does not read is unknown.
secrets: a secret in a tracked file (decision public-paths-no-scrub), one item line per file: a base name that
  guard_env.names_secret_file takes, or a private-key header whose first line after it, armor fields and blank lines
  aside, opens with 60 or more base64 characters. It prints the path and the line number, never the text. An empty
  file with such a name under a test path passes. A binary file, a link and a submodule are judged by name only. A
  file that cannot be read makes the group unknown, unless a gap stands.
scripts: tracked scripts against three rules, one item line per file. Each JavaScript, TypeScript and Python file:
  guard_browser.file_hits, with the text of its relative imports added (for Python, the modules beside it too), shell
  files left out. Each shell script, Makefile recipe line, package.json script and `run:` block: the machine-wide
  kill reads of hooks/guard_kill.py. The same, `run:` blocks aside: guard_rm_var.rm_after_cd_hits, and a `set -e`
  before the `cd` passes. A delete after a `cd` in a `run:` block is left out, since GitHub's default `bash -e` stops
  at a failed `cd`. Known limit: a `run:` block with its own `shell:` that has no `-e` is not read for it either.
  Not read: a `run:` value that goes on over plain lines, a recipe after `;` on the rule line, and output thrown away.
  n/a with no script. A file that cannot be read makes the group unknown, unless a gap stands.
markers: a full triplet of conflict markers in one committed file (decision commit-refuses-conflict-markers), by the
  reads of hooks/guard_merge.py over `git diff --check` from the empty tree to HEAD. A git call that did not run is
  unknown. Not read: a file that git takes as binary.
map: skills/plain-english-map/scripts/map-check.mjs of this checkout, run in the child (rule tokens-read-map-first).
  No tracked map.config.json is n/a. Exit 1 is a gap. No node, no typescript, a hang or another exit is unknown.
scorecard: not a probe. It reads the group lines from stdin and rewrites the layout's scorecard kind file in
  the child, in place: one table, columns Group, Score, Gold standard, Gap, Source.
strict: every group but scorecard, and lint/find_copies.py, over one child in this process (decision
  `strict-run`). It also runs lint/check_agent_models.py on each tracked `.claude/agents/*.md` of the child. Each `lag`
  item is a miss of its own, and an unread one is unknown. Not counted: `no test on merge` in a private repo with
  `requiredChecks` "none" and no pull_request workflow, and a rolled-out mark or extras file that `layout` already misses; one line says each. Each
  `pinned on purpose` line is printed, and is a miss unless its comment cites a grant with a date, a time and quoted words.
  `hooks` reads this checkout. BASE_SHA is the child's origin/main, over any caller value. PR_BODY is empty and
  HEAD_SHA and GITHUB_EVENT_PATH are unset, so a caller's pull request body clears no gap of the child and an
  `aligned` gap is a miss. FACTS_FIXTURE and GITHUB_REPOSITORY are unset and FACTS_REPO is the repo of the child's own
  origin, so `facts` reads no caller source. An origin off GitHub sets none, so a claim there is unknown.
  It judges each printed score and item grade, never an exit code. `in shape`, `pass`, `n/a` and `parent-covered`
  pass. `not rolled out`, `partial`, `out`, `gap` and `known gap` are misses, and so are `ci: n/a`, a copy, a
  `known exemption` line and a valid iOS exemption file. `unknown`, a crash, a probe's own hang stop, no group
  line, no origin/main or an uncommitted tree is unknown. So is a checkout that lacks commits of origin/main, behind
  or diverged, and a `words` `unread: N files` note. One that is only ahead is judged as it is. A missed group
  score with ungraded lines shows them under its group line. They add nothing to the miss count.
  Each row the parent marks `hand:<id>` (HAND_FILES) is read from the `hand` group of the child's scorecard. A `gap`,
  `partial` or `out` reading is a miss. A `pass` whose source is not proven is unknown, and so is a missing, duplicate,
  unknown or stale id. A marker is `<!-- hand:<id>[ n/a][ warn][ w<N>][ reads: <git pathspec> ...] -->`. On a `warn`
  row, each of these prints one `warning:` line and counts as neither a miss nor an unknown. A reading is stale
  when a file that its row reads or that it cites changed since the named child commit, the scorecard aside; a row with
  no `reads:` reads every file. It is also stale when the row's text changed since the named parent commit and some
  change did not raise `w`. The group line may add `; child <sha>, parent <sha>: <id>, <id>` for rows read later.
  A `ran` command is never run.
  One line per miss or unknown, then one per `n/a` and `ran` reading, then `strict: fail - ...` (exit 1, any miss),
  `strict: unknown - ...` (exit 2) or `strict: pass - ...` (exit 0), with the child and parent commits.
  It writes no file and no bytecode past its top imports. A hung git inside `words` stalls the command: lint/check_glossary.py `git` takes no hang stop.
tool-versions: the versions a child states, against what its CI sets (decision tool-pins). Homes
  are the root `.tool-versions`, `.python-version`, `.nvmrc` and `.node-version`; a root package.json `engines.node` is a
  floor that must allow the node home. It reads `<tool>-version` and `<tool>-version-file` on each step's `with:` and each
  job's workflow call, in workflows and action files: a literal, a list, `matrix.K`, `env.K`, an input's `default:`; an
  input with no default passes, and a `null` or block default is unknown. Gaps: two homes that disagree, a value that
  differs from the home, a value with no home, an unquoted 3.10 (YAML reads it as 3.1), and a python older than the one
  this checkout's `.tool-versions` pins. A comment `pinned: <reason>` at the pin, or at the key of its matrix list, clears
  a difference and an old version, never a missing home. n/a with no home and no setup step. Not read: a setup step with
  no version, the runner's own python3, a version file in a subfolder, a Dockerfile, a Makefile, `requires-python`.

lifts: the child's tracked .claude/settings.json and settings.local.json lift no guard. A gap: `disableAllHooks` true,
  a `permissions.defaultMode` of bypassPermissions or acceptEdits, a `permissions.allow` of every Bash command, an
  `autoMode` key, an `env` name that our settings.json sets or that a file of the guard set reads from its environment
  (but for the names the system or the runner owns, SYSTEM_ENV), or a PreToolUse or PermissionRequest hook whose
  command or script answers allow once comments and Python docstrings are left out. The script of a `run-hook.sh` is
  the one in the wrapper's folder, never a root file of that name, and a path after a `cd` is read from that folder. A script that is no tracked file
  is unknown, but for a program of a bin folder outside the project, a node_modules program and a `-m` module that
  no tracked file is: each reads as its bare name does. A paragraph of the child's rule files that names the key, or the hook's script, says "known exemption"
  and names a live `rule:<id>` passes it, as for `supersede`. No tracked settings file is n/a; an unreadable one is
  unknown. Limits: the env names are the reads written with `os.environ`, `getenv` or `env`, of a literal or a named
  string; a hook is not run, so an answer built from parts, or made by a file that its script calls, is not seen. A
  child script that does by itself what a guard refuses is for the group `scripts` and the hand row `own-checks`.

parent: each group of GROUPS on claude-settings' own tree, bin/ and actions/ included, but the ones PARENT_SKIPS names
  with a reason, each as one `n/a on parent` line. PARENT_ITEM_SKIPS names the items alone that a group leaves out.
  Exit 1: a gap. Exit 2: no gap, and a group unread.
"""
import argparse
import ast
import bisect
import collections
import contextlib
import datetime
import difflib
import fnmatch
import functools
import http.client
import importlib.machinery
import importlib.util
import io
import itertools
import json
import os
import pathlib
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.etree import ElementTree

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
import guard_pointer  # noqa: E402  the one reader of the pointer checkout

if __name__ == "__main__":
    guard_pointer.run_from_pointer(__file__)  # before the reads that an installed copy cannot make
import check_tool_pins  # noqa: E402  the one home of the `.tool-versions` reader and of `matches`
import children  # noqa: E402  the one reader of the child list
import layout  # noqa: E402  the one home of every kind's path
import git_reads  # noqa: E402  the one home of the shallow probe (hooks/git_reads.py)
import ruled_store  # noqa: E402  the one home of a git status read of named paths (uncommitted_paths)
import rule_audit  # noqa: E402  the one home of the live rule anchors
import swift_scan  # noqa: E402  the one home of the Swift reader (lint/swift_scan.py)
import _nowindow  # noqa: E402  the one home of a no-window child start
import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)
from git_bash import find_git_bash  # noqa: E402  the one home of the Git Bash lookup (hooks/git_bash.py)
from ui_suffixes import SCREEN_SUFFIXES, SCRIPT_UI_SUFFIXES, app_files, has_reader, screen_files  # noqa: E402  the screen files, and those ste_lint reads
from shared_names import LOCK_FILES, SETTINGS_REPO, VERSION_HOME_FILES, config_dir  # noqa: E402  the one home of the lock and version files, the repo name and the live config folder
from guard_core import CD_WORDS, GLUED_OPEN, INLINE_SCRIPT_SHELLS, basename, nested_script, resolve_command, segment_tokens, strip_redirections  # noqa: E402
from guard_core import ASSIGNMENT, LOOP_KEYWORDS, split_segments, strip_heredoc_bodies  # noqa: E402
from guard_core import WRAPPER_VALUE_FLAGS, _walk_wrappers, _wrapper_flags  # noqa: E402  the one home of a command wrapper's flags
from guard_paths import WORKFLOW_WRAPPERS  # noqa: E402  the one home of `xvfb-run`'s value flags
from guard_stream import FG_INTERPRETERS, SCRIPT_INTERPRETER, _script_operand  # noqa: E402  the one home of an interpreter's script
from guard_stream import cpu_heavy_hits  # noqa: E402  the one home of a heavy command (the CPU brake's read)
from guard_env import SUBSTITUTION_PLACE_RE, _ampersand_split, _substitutions  # noqa: E402  the one home of a lone `&` and of a `$(...)`
from ci_wake import shell_segments  # noqa: E402  the one home of a command line's simple commands
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the rollup job's name (hooks/required_check.py)
from workflow_steps import ci_block, ci_list, ci_triggers, ready_job_groups, uncommented  # noqa: E402  the one home of the reader of a workflow's lines, `on:` and readyChecks names
from workflow_steps import job_block, job_ids  # noqa: E402  the same home: a workflow's jobs
from workflow_steps import block_scalar, drop_comment  # noqa: E402  the same home: a `run:` value's text
from guard_env import names_secret_file, substitution_commands  # noqa: E402  the one secret-name list and `$(...)` read
import guard_browser  # noqa: E402  the one home of a browser launch with no mock keychain
import guard_kill  # noqa: E402  the one home of a machine-wide kill
import guard_merge  # noqa: E402  the one home of the conflict-marker reads
import guard_rm_var  # noqa: E402  the one home of a delete after a cd
from workflow_steps import BLOCK_HEADER  # noqa: E402  the same home: a line that opens a block scalar
from workflow_steps import FOLD_MARK as CI_FOLD_MARK, scalar_value as ci_scalar, step_inputs  # noqa: E402  the same home: a step's values

# bin/shoot holds the same default; lint/test_compliance_probes.py pins the two equal.
SHOOT_CONFIG = ".claude/shoot.json"
# The pinned CI image of the iOS standard (skills/ios-apps). The starter writes the same name; its test pins the two equal.
IOS_RUNNER = "macos-26"
# The Xcode major that image holds. A preview image of a later major passes where the repo states the SDK it is for.
IOS_RUNNER_XCODE = 26
# The one CI exemption form of the iOS standard (skills/ios-apps): an app that needs a newer SDK than any macOS image holds.
IOS_CI_EXEMPTION = "tools/ios-ci-exemption.json"
# The one home of the test-pick check (skill ci-hygiene, step 22).
PICK_CHECK = os.path.join(os.path.dirname(HERE), "skills", "ci-hygiene", "pick_check.py")
# The account values bin/ios-ship reads from ~/.config/ios-ship/account.json. A test pins them to bin/ios-ship.
ACCOUNT_KEYS = ("team_id", "device_udid", "asc_key_path", "asc_key_id", "asc_issuer_id")
# Claude Code's own folders in .claude. Claude Code fixes their names, so no repo chooses them.
CLAUDE_CODE_DIRS = {"agents", "commands", "hooks", "skills", "output-styles", "worktrees"}
TOKEN_FILE = re.compile(r"^(design[-_]?)?tokens\.(json|css|scss|ts|js|swift)$", re.I)
SCREENSHOT_SCRIPT = re.compile(r"(^|/)[^/]*(screenshot|shoot)[^/]*\.(sh|mjs|js|ts|py)$", re.I)
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|fixtures?|spec)/|(^|/)test_[^/]*$|\.(test|spec)\.[^/]+$", re.I)
# The files the `waiter-loops` reading covers, tests aside: CI files and tool scripts, where a session or a job waits.
WAITER_FILES = re.compile(r"^(\.github/workflows/|scripts/|tools/|bin/|Makefile$)|\.sh$|(^|/)action\.ya?ml$")
MAKE_TARGET = re.compile(r"^(screenshot|shoot)[\w-]*\s*:", re.M)
NUM = r"(\d+|one|two|three|four|five|six)"
RANGE = NUM + r"( ?(-|to|or) ?" + NUM + r")?"
WHO = r"((parallel|concurrent|build|open|running|workflow|cloud|at once) ){0,2}(lanes?|threads?|agents?|workers?|builders?)\b"
LANE_CAP = re.compile(
    r"\b(at most|no more than|up to|max(imum)?( of)?|cap(ped)? (at|of)|limit(ed)? (to|of|at)) " + RANGE + " " + WHO
    + r"|\b" + RANGE + " " + WHO + r"( max(imum)?\b| at a time\b| at once\b| in parallel\b)"
    + r"|\b" + NUM + r" or " + NUM + r" at a time\b", re.I)
# An owner-named cap carries its source, as the repos write a ruling: "(owner, <date>)".
OWNER_NAMED = re.compile(r"\((owner|ruling)\b|\b(owner|ruling)\b[^.]*\d{4}-\d{2}-\d{2}", re.I)
QUOTES = {"\"": "\"", "'": "'", "`": "`", "\u201c": "\u201d", "\u2018": "\u2019"}  # a cap in quotes is cited, not set


# BANDAID, named: the words group stops after this many seconds, for a file shape the read is not yet fast on.
# Cause: unknown file shapes. The deadline turns a stall into an "unknown" that names the file. Read at run time.
WORDS_DEADLINE = 300.0


class CannotRun(Exception):
    pass


class DeadlineHit(Exception):
    """The words group ran past WORDS_DEADLINE."""


def tracked(root):
    """Tracked file paths of `root`, `/` separated."""
    try:
        done = _nowindow.run(["git", "-C", root, "ls-files", "-z"], capture_output=True)
    except OSError as err:
        raise CannotRun("git: %s" % err)
    if done.returncode != 0:
        raise CannotRun("git ls-files: %s" % done.stderr.decode(errors="replace").strip())
    return [p for p in done.stdout.decode("utf-8", "replace").split("\0") if p]


def read(root, rel, encoding="utf-8"):
    try:
        with open(os.path.join(root, *rel.split("/")), encoding=encoding) as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None


def text_of(raw):
    """The text of a file's bytes, its bad bytes replaced, or None for a binary file."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", "replace")
    return None if b"\0" in raw else raw.decode("utf-8", "replace")


def finish(group, lines, verdict, code):
    # The group line comes first, as the skill writes it: scorecard files each item under the group line above it.
    print("%s: %s" % (group, verdict))
    for line in lines:
        print(line)
    return code


def git_ok(root, *args):
    """The completed `git -C root <args>`, or None when git cannot start."""
    try:
        return _nowindow.run(["git", "-C", root, *args], capture_output=True)
    except OSError:
        return None


def waiting_copy(root):
    """None when `root` names no waiting page. Else "present", "missing waiting copy: ..." or "unknown - ...": whether the
    waiting-data folder (decision waiting-data-in-repo) is on the record branch, read with git from the local ref, then
    origin's. A ref that is not there (a shallow CI clone) is unknown, never a pass and never a fail."""
    try:
        if layout.waiting_page(root) == "unknown":
            return None
        branch, home = layout.record_branch(root), layout.path(root, "waiting-data")
    except layout.LayoutError as err:
        return "unknown - waiting copy: %s" % err
    seen = False
    for ref in ("refs/heads/" + branch, "refs/remotes/origin/" + branch):
        probe = git_ok(root, "rev-parse", "--verify", "-q", ref + "^{commit}")
        if probe is None or probe.returncode not in (0, 1):
            return "unknown - waiting copy: git cannot read %s" % ref
        if probe.returncode == 1:
            continue
        listed = git_ok(root, "ls-tree", "-r", "--name-only", ref, "--", home)
        if listed is None or listed.returncode != 0:
            return "unknown - waiting copy: git cannot list %s" % ref
        seen = True
        if any(line.startswith(home + "/") for line in listed.stdout.decode("utf-8", "replace").splitlines()):
            return "present"
    if not seen:
        return "unknown - waiting copy: no record branch %s here or on origin" % branch
    return "missing waiting copy: %s/ on record branch %s" % (home, branch)


def probe_layout(root):
    try:
        rolled = layout.rolled_out(root)
        kinds = layout.kinds(root)
        extras = layout.layout().get("extras", "")
        kept = layout.unmoved(root)  # a kind legacy-repos keeps where this repo holds it now
    except layout.LayoutError as err:
        raise CannotRun(str(err))
    homes = {k["path"].strip("/") for k in kinds.values()} | set(kept.values())
    above = {h.rsplit("/", i)[0] for h in homes for i in range(1, h.count("/") + 1)}
    legacy = {layout.legacy(n): n for n in kinds if kinds[n].get("set") != "extra" and layout.legacy(n) not in homes}

    def covered(folder):
        return folder in above or any(folder == h or folder.startswith(h + "/") for h in homes)

    files = tracked(root)
    stray = set()
    for rel in files:
        parts = rel.split("/")[:-1]
        for depth in range(1, len(parts) + 1):
            folder = "/".join(parts[:depth])
            parent = "/".join(parts[:depth - 1])
            if covered(folder):
                if folder in above:
                    continue
                break
            if depth == 1 and folder.startswith("."):
                break  # a tool's own folder (.github, .vscode), not a repo choice
            if parent == ".claude" and parts[depth - 1] in CLAUDE_CODE_DIRS:
                break
            stray.add(folder)
            break
    lines = []
    for folder in sorted(stray):
        note = " (legacy home of %s, moves to %s)" % (legacy[folder], kinds[legacy[folder]]["path"]) if folder in legacy else ""
        lines.append("  folder %s/: neither a layout kind nor an extra%s" % (folder, note))
    for name, kind in kinds.items():
        home = kept.get(name, kind["path"].strip("/"))
        if kind.get("set") == "core" and not any(f == home or f.startswith(home + "/") for f in files):
            lines.append("  missing core kind %s: %s" % (name, kind["path"]))
    waiting = waiting_copy(root)
    if waiting and waiting.startswith("missing"):
        lines.append("  " + waiting)
    unread = waiting if waiting and waiting.startswith("unknown") else None
    waits = ["  " + unread] if unread else []
    unread_items = []  # graded, so that `strict` counts each beside another finding
    for rel, why in many_records(root, files, homes):
        if why:
            unread_items.append("  %s: unknown - %s" % (rel, why))
        else:
            lines.append("  %s: gap - holds many records" % rel)
    faults, why = shared_faults(root, files)
    lines += ["  %s: gap - %s" % (extras, fault) for fault in faults]
    if why:
        unread_items.append("  %s: unknown - %s" % (extras, why))
    if not unread and unread_items:
        unread = "unknown - " + unread_items[0].strip().replace(": unknown - ", ": ")
    if not rolled:
        if unread and not lines:
            return finish("layout", unread_items, unread, 2)  # an unread branch is never a clear preview
        # A preview carries no grade: `strict` counts the roll-out once, and each finding rides on it.
        lines = ["  preview" + line[1:].replace(": gap - ", ": ") for line in lines]
        total = len(lines)
        return finish("layout", lines + waits + unread_items,
                      "not rolled out (no %s with rolled-out: true); %d preview finding(s)" % (extras, total), 0)
    if lines:
        return finish("layout", lines + waits + unread_items, "out - %d finding(s)" % len(lines), 1)
    if unread:
        return finish("layout", unread_items, unread, 2)  # an unread branch is never a pass
    return finish("layout", lines, "in shape", 0)


def comment_stays_open(line):
    """True when `line` opens an HTML comment that does not close on it and that hides the lines after it."""
    at = 0
    while True:
        # One pass from the left: a tick inside a comment opens no span, and a `<!--` inside a span opens no comment.
        mark = SPAN_OR_COMMENT.search(line, at)
        if not mark:
            return False
        if mark.group() != "<!--":
            at = mark.end()
            continue
        end = line.find("-->", mark.start() + 2)  # "<!-->" is a whole comment
        if end < 0:
            # A comment that starts its line hides what follows. One in mid-line that does not close on it is text.
            return line.lstrip().startswith("<!--")
        at = end + 3


def level_one_headings(text):
    """The count of level-one headings of the Markdown `text`, outside front matter, fenced code, HTML comments and
    `<pre>` blocks. A fence that nothing closes hides the rest of the file, as it does when Markdown renders it."""
    rows = text.splitlines()
    if rows[:1] == ["---"] and "---" in rows[1:]:
        rows = rows[rows.index("---", 1) + 1:]
    found, fence, shut, above = 0, None, None, ""  # `shut` closes the open comment or `<pre>` block
    for line in rows:
        if shut:
            end = line.lower().find(shut)
            if end >= 0:
                shut = "-->" if comment_stays_open(line[end + len(shut):]) else None
            above = ""
            continue
        opened = fence_after(fence, line)
        if fence or opened:
            fence, above = opened, ""
        elif PRE_BLOCK.match(line):
            shut, above = None if "</pre>" in line.lower() else "</pre>", ""
        else:
            starts = line.lstrip().startswith("<!--")
            # `# Title`, or a line of `=` under a paragraph's line.
            if re.match(r" {0,3}#(\s|$)", line) or (above and re.match(r" {0,3}=+\s*$", line)):
                found += 1
                above = ""
            else:
                above = "" if starts or LIST_ITEM.match(line) or re.match(r"\s*([#>|]|$)", line) else line
            if comment_stays_open(line):
                shut, above = "-->", ""
    return found


def many_records(root, files, homes):
    """(path, None) for each file of `files` that holds many records, and (path, why) for each that cannot be read.
    `homes` are the paths of the layout's kinds: a file that is a kind of its own is none."""
    try:
        folders = layout.folders(root, "record")
    except layout.LayoutError as err:
        raise CannotRun(str(err))
    # Names are compared in lower case: a file system that ignores case takes DECISIONS.MD for decisions.md.
    folders = [folder.lower() for folder in folders]
    homes = {home.lower() for home in homes}
    out = []
    for rel in files:
        name = rel.lower()
        if name in homes or not name.endswith(".md"):
            continue
        if name[:-3] in folders:
            out.append((rel, None))
        elif name.startswith(tuple(folder + "/" for folder in folders)):
            text = read(root, rel, "utf-8-sig")  # a byte order mark would hide the first heading or the front matter
            if text is None:
                out.append((rel, "cannot be read"))
            elif level_one_headings(text) > 1:
                out.append((rel, None))
    return out


def shared_faults(root, files):
    """(faults, why unknown or None) of the child's shared-resources declaration (decision shared-resource-owner)."""
    try:
        entries = layout.shared_resources(root)
    except layout.LayoutError as err:
        return [one_line(err)], None
    if not entries:
        return [], None
    name = layout.repo_name(root)
    if name is None:
        return [], "no GitHub origin, so the owner repo's preflight cannot be judged"
    faults = []
    for entry in entries:
        if "holds" not in entry or entry["owner"].lower() != name:
            continue  # a path of another repo's tree is not judged here
        held = posixpath.normpath(entry["holds"].replace("\\", "/"))
        if held != "." and not any(f == held or f.startswith(held + "/") for f in files):
            faults.append("shared-resources %s: holds %s is missing in the owner repo"
                          % (one_line(entry["name"]), one_line(entry["holds"])))
    return faults, None


def shoot_config(root):
    """(config dict or None, why not)."""
    text = read(root, SHOOT_CONFIG)
    if text is None:
        return None, "no %s" % SHOOT_CONFIG
    try:
        data = json.loads(text)
    except ValueError as err:
        return None, "%s does not parse: %s" % (SHOOT_CONFIG, err)
    if not isinstance(data, dict):
        return None, "%s is not an object" % SHOOT_CONFIG
    # The refusals bin/shoot makes, so a config shoot would refuse is never a pass.
    routes, sizes, themes = data.get("routes"), data.get("sizes", [1]), data.get("themes", ["light"])
    if not isinstance(data.get("baseUrl"), str) or not data["baseUrl"]:
        return None, "%s needs baseUrl" % SHOOT_CONFIG
    if not isinstance(routes, list) or not routes or not all(isinstance(r, str) or (isinstance(r, dict) and isinstance(r.get("path"), str)) for r in routes):
        return None, "%s needs a list of routes" % SHOOT_CONFIG
    if not isinstance(sizes, list) or not sizes or not all(isinstance(w, int) and not isinstance(w, bool) and w > 0 for w in sizes):
        return None, "%s: sizes is not a list of widths" % SHOOT_CONFIG
    if not isinstance(themes, list) or not themes or not all(t in ("light", "dark") for t in themes):
        return None, "%s: themes holds light and dark only" % SHOOT_CONFIG
    if "ignoreHTTPSErrors" in data and not isinstance(data["ignoreHTTPSErrors"], bool):
        return None, "%s: ignoreHTTPSErrors is true or false" % SHOOT_CONFIG
    for route in routes:
        if not isinstance(route, dict):
            continue
        if "steps" in route and not shoot_steps_ok(route["steps"]):
            return None, "%s: steps is a non-empty list; each route step is {click: css} or {wait: css, state: visible or hidden}" % SHOOT_CONFIG
        stored = route.get("localStorage", {})
        if not isinstance(stored, dict) or not all(isinstance(v, str) for v in stored.values()):
            return None, "%s: localStorage is an object of strings" % SHOOT_CONFIG
    return data, ""


def shoot_steps_ok(steps):
    """True for a non-empty list of route steps: {click: css} and {wait: css, state?: visible|hidden}."""
    def selector(v):
        return isinstance(v, str) and v.strip() != ""

    def step_ok(step):
        if not isinstance(step, dict):
            return False
        if "click" in step:
            return list(step) == ["click"] and selector(step["click"])
        if "wait" in step:
            return set(step) <= {"wait", "state"} and selector(step["wait"]) and step.get("state", "visible") in ("visible", "hidden")
        return False
    return isinstance(steps, list) and bool(steps) and all(step_ok(s) for s in steps)


# A dot folder holds a tool's copy (a vendored skill), and these folders hold another's code or a build's output: none
# is the repo's own.
NOT_OWN = re.compile(r"(^|/)(\.|node_modules/|vendor/|third_party/|dist/)")
# The same for a read of what someone writes, where a repo's own dot folder counts (.github/, .githooks/, .claude/hooks/):
# only a dot folder that holds a copy of a tool, or a build's output, is left out.
TOOL_COPY = re.compile(r"(^|/)(\.(claude|agents|codex|cursor|gemini)/(skills|plugins|worktrees)/|\.github/skills/"
                       r"|\.(yarn|venv|build)/|node_modules/|vendor/|third_party/|dist/)")
# A file's own claim that a tool wrote it, as a comment or as a JSON key. A bare "generated" or "do not edit" is none:
# a generator, a file that only names what it reads, and a list that asks for care are written by hand.
SAYS_GENERATED = re.compile(
    r"^\W*(?:(?:this|the) (?:file|module|page) (?:is|was) )?(?:auto[- ]?|@)?generated\b(?: (?:by|from)\b|[ \t.*/>-]*$)"
    r"|@generated\b|\bthis file (?:is|was) (?:auto[- ]?)?generated\b"
    r"|\bgenerated\b.*\bdo not (?:hand[- ])?edit\b|\bdo not (?:hand[- ])?edit\b.*\bgenerated\b"
    r"""|"_?generated(?:_?by)?"\s*:|"(?:_?comment|//|\$comment)"\s*:\s*"generated\b""", re.I | re.M)


def says_generated(text):
    """True when the first lines of `text` say that the file is generated."""
    return bool(SAYS_GENERATED.search(re.match(r"(?:.*\n?){0,5}", text).group(0)[:2000]))


def hand_written(root, rel):
    """False for a file that nobody writes by hand: a tool's copy (TOOL_COPY), a lock file, a minified file, or one
    that says it is generated."""
    at = rel.rfind("/") + 1
    name = rel[at:]
    # the folders only: a dot file at hand, such as .zshrc, is the repo's own
    if TOOL_COPY.search(rel[:at]) or name in LOCK_FILES or ".min." in name.lower():
        return False
    return not says_generated(read(root, rel) or "")


TAKES_PICTURE_COMMAND = r"\bplaywright\s+screenshot\b|\bsimctl\s+io\s+\S+\s+screenshot\b"
OWN_COMMAND = re.compile(TAKES_PICTURE_COMMAND)
TAKES_PICTURE = re.compile(r"\.screenshot\(|--screenshot\b|\bscreencapture\b|" + TAKES_PICTURE_COMMAND)
COMMENT_LINE = re.compile(r"^\s*(?:#|//|/?\*).*$", re.M)


def takes_picture(text):
    """True when `text`, whole-line comments aside, takes a picture itself and leaves it to no shared tool."""
    return bool(TAKES_PICTURE.search(COMMENT_LINE.sub("", text)))


def own_screenshot_command(root, files):
    """([(name, its text)] of the repo's own screenshot commands, the files that cannot be read)."""
    found, unread = [], []
    for rel in files:
        if SCREENSHOT_SCRIPT.search(rel) and not TEST_PATH.search(rel) and not NOT_OWN.search(rel):
            text = read(root, rel)
            if text is None:
                unread.append(rel)
            found.append((rel, text or ""))
    for make in ("Makefile", "makefile", "GNUmakefile"):
        text = read(root, make) if make in files else None
        if text:
            for m in MAKE_TARGET.finditer(text):
                recipe = itertools.takewhile(lambda line: line.startswith("\t") or not line, text[m.end():].split("\n")[1:])
                found.append(("%s target %s" % (make, m.group(0).rstrip(": ")), "\n".join(line.lstrip("\t@-+") for line in recipe)))
    for flow in (f for f in files if WORKFLOW.search(f)):
        text = read(root, flow)
        if text is None:
            unread.append(flow)
            continue
        ran = "\n".join(line for line in uncommented(text) if not STEP_NAME.match(line) and OWN_COMMAND.search(line))
        if ran:
            found.append(("%s run line" % flow, ran))
    for pkg in (f for f in files if (f == "package.json" or f.endswith("/package.json"))
                and not TEST_PATH.search(f) and not NOT_OWN.search(f)):
        text = read(root, pkg)
        try:
            scripts = json.loads("?" if text is None else text or "{}").get("scripts") or {}
            for key in scripts:
                command = str(scripts[key])
                started = [posixpath.normpath(posixpath.join(posixpath.dirname(pkg), word.strip("\"'"))) for word in command.split()]
                pictures = [body for rel in started if rel in files and not TEST_PATH.search(rel) and not NOT_OWN.search(rel)
                            for body in [read(root, rel) or ""] if takes_picture(body)]
                if pictures or OWN_COMMAND.search(command) or re.search("screenshot|shoot", key, re.I):
                    found.append(("%s script %s" % (pkg, key), "\n".join([command] + pictures)))
        except (ValueError, AttributeError, TypeError):
            unread.append(pkg)
    return found, unread


SHARED_TOOLS = os.path.join(os.path.dirname(HERE), "bin")
# The tools of bin/ that a child would write its own copy of (decisions shoot-is-one-shared-command, shared-screen-check,
# duo-fold-tool, ios-ship-is-one-shared-tool). Every other name there, such as merge or mail, is an everyday word.
COPIED_TOOLS = ("duo-fold", "ios-ship", "screen-check", "shoot")
TOOL_FOLDERS = re.compile(r"(^|/)(scripts|tools|bin)/")
SCRIPT_TOOL_SUFFIXES = (".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".swift")


def own_shared_tools(root, files):
    """The tracked scripts, tests aside, that take the base name of a tool in COPIED_TOOLS: an own copy of it. Known
    limit: a renamed copy passes. A module that shares a name, such as src/merge.ts, is no script: it has no shebang and sits in
    no tool folder."""
    import check_glossary  # the one home of the script suffixes and their comment styles
    shells = tuple(s for s, lang in check_glossary.SCRIPT.items()
                   if lang in (check_glossary.SH, check_glossary.PS, check_glossary.BAT)) + (".zsh",)
    try:
        names = {os.path.splitext(n)[0] for n in os.listdir(SHARED_TOOLS) if os.path.isfile(os.path.join(SHARED_TOOLS, n))}
    except OSError as err:
        raise CannotRun("the shared tools cannot be listed: %s" % err)
    if set(COPIED_TOOLS) - names:
        raise CannotRun("bin/ holds no %s, which COPIED_TOOLS names" % ", ".join(sorted(set(COPIED_TOOLS) - names)))
    found = []
    for rel in files:
        stem, suffix = os.path.splitext(rel.rsplit("/", 1)[-1])
        if stem not in COPIED_TOOLS or TEST_PATH.search(rel) or NOT_OWN.search(rel) or rel.startswith("docs/"):
            continue
        suffix = suffix.lower()
        if (suffix in shells or (suffix in SCRIPT_TOOL_SUFFIXES and TOOL_FOLDERS.search(rel))
                or (suffix in ("",) + SCRIPT_TOOL_SUFFIXES and (read(root, rel) or "").startswith("#!"))):
            found.append(rel)
    return found


def unread_kinds(root, files):
    """The kinds of screen text that no reader covers and that the app files of `root` hold, each named."""
    own = app_files(root, files)

    def held(*suffixes):
        return [f for f in own if f.lower().endswith(suffixes)]

    kinds = []
    if held(".tsx", ".jsx"):
        kinds.append("strings in .tsx or .jsx variables")
    if any("<script" in (read(root, f) or "") for f in held(".vue")):
        kinds.append("Vue <script> strings")
    if held(".swift"):
        kinds.append("one-word Swift strings")
    if held(".storyboard", ".xib"):
        kinds.append("storyboard and .xib text")
    if any("UsageDescription" in (read(root, f) or "") for f in held("project.yml", ".pbxproj")):
        kinds.append("usage text set in project.yml or .pbxproj")
    return kinds


def ui_copy_grade(root, files):
    """(grade, why) of the screen text of `root`: every app screen file (screen_files) read by ste_lint. pass: all
    read, no error. gap: an error, each named by file and line. unknown: a file that cannot be read, a lint that
    crashed, or a screen kind with no reader. n/a: no app screen file."""
    try:
        shown = screen_files(root, files)
        scripts = own_scripts(root, files)
        kinds = unread_kinds(root, files)
        if not shown and not scripts:
            return "n/a", "no app screen file" + ("; no reader covers %s" % ", ".join(kinds) if kinds else "")
        import ste_lint  # lazy: only a child with screen files loads the lint
        config = ste_lint.load_config(root)
        if config.get("_error"):  # the defaults would stand in for settings that no one read
            return "unknown", "%s cannot be read: %s" % (os.path.basename(config["_path"]), one_line(config["_error"]))
        linter = ste_lint.Linter(config)
    except Exception as err:
        return "unknown", "the screen text lint did not run: %s" % one_line(str(err))
    unnamed = ". No reader covers %s" % ", ".join(
        ["text that .js or .ts code builds", "text in braces", ".astro front matter"] + kinds)
    errors, unread = [], []
    for rel in shown + scripts:
        if rel not in scripts and not has_reader(rel):
            unread.append("%s: no reader for %s" % (rel, os.path.splitext(rel)[1].lower()))
            continue
        try:
            found = linter.check_ui(rel, ste_lint.read_ui_text(os.path.join(root, *rel.split("/"))))
        except (OSError, ValueError) as err:
            unread.append("%s: cannot be read: %s" % (rel, one_line(str(err))))
        except Exception as err:
            unread.append("%s: the lint crashed: %s" % (rel, one_line(repr(err))))
        else:
            errors += ["%s:%d %s" % (rel, f.line, f.code) for f in found if f.severity == "error"]
    if errors:
        why = "%d error(s): %s" % (len(errors), "; ".join(errors))
        return "gap", why + ("; not read: %s" % "; ".join(unread) if unread else "") + unnamed
    if unread:
        return "unknown", "%d file(s) not read: %s" % (len(unread), "; ".join(unread)) + unnamed
    if not shown:
        return "n/a", "no app screen file, and no script sets screen text with an error" + unnamed
    return "pass", "%d screen file(s) read, 0 errors%s" % (len(shown), unnamed)


def own_scripts(root, files, excluded=True):
    """The app's plain .js and .ts files that someone writes: a text sink in one sets screen text. `excluded` False keeps
    the paths .ste-lint-exclude names."""
    return [f for f in app_files(root, files, excluded) if f.lower().endswith(SCRIPT_UI_SUFFIXES)
            and not NOT_OWN.search(f) and not f.lower().endswith(".d.ts") and hand_written(root, f)]


def hidden_screen_copy(root, files):
    """([(entry, screen file)] of each thing that hides screen text from the lint, [hidden scripts that cannot be read]).
    Such a thing is an .ste-lint-exclude entry, a .ste setting that excludes a file or turns a rule off, or a ste-disable
    mark. One that hides no error in a screen file by a rule or a mark, or no screen file by a path, is none. A plain
    script counts only where it hides an error."""
    import ste_lint  # lazy, as in ui_copy_grade
    import stale_cites
    shown = screen_files(root, files)
    every = screen_files(root, files, excluded=False)
    hidden = []
    entries = stale_cites.exclude_entries(root)
    for rel in every:
        if rel not in shown:
            hidden += [(entry, rel) for entry, rx in entries if rx.match(rel)][:1]
    config = ste_lint.load_config(root)
    name = os.path.basename(config.get("_path") or ".ste.json")
    linter = ste_lint.Linter(config)
    whole = ste_lint.Linter(dict(config, disable=[], enable=[]))
    def set_excludes(rel):
        return [("%s (%s)" % (pattern, name), rel) for pattern in config.get("exclude") or []
                if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(os.path.basename(rel), pattern)][:1]

    for rel in shown:
        hidden += set_excludes(rel)
    scripts = own_scripts(root, files)
    unread = []
    for rel in own_scripts(root, files, excluded=False):
        by_path = set_excludes(rel) if rel in scripts else [(entry, rel) for entry, rx in entries if rx.match(rel)][:1]
        if not by_path:
            continue
        try:
            found = whole.check_ui(rel, ste_lint.read_ui_text(os.path.join(root, *rel.split("/"))), marks=False)
        except Exception:  # ui_copy_grade reads no hidden file, so it is named here
            unread.append(rel)
            continue
        if any(f.severity == "error" for f in found):
            hidden += by_path
    for rel in shown + scripts:
        if not (has_reader(rel) or rel.lower().endswith(SCRIPT_UI_SUFFIXES)):
            continue
        try:
            text = ste_lint.read_ui_text(os.path.join(root, *rel.split("/")))
            if linter.enabled >= whole.enabled and "ste-disable" not in text:
                continue  # nothing can hide in it, so it is not linted again
            unmarked = [f for f in whole.check_ui(rel, text, marks=False) if f.severity == "error"]
            marked = {(f.line, f.code) for f in whole.check_ui(rel, text) if f.severity == "error"}
        except Exception:  # ui_copy_grade names the file it cannot read
            continue
        hidden += [("%s (%s)" % (code, name), rel) for code in sorted({f.code for f in unmarked} - linter.enabled)]
        hidden += [("ste-disable mark for %s on line %d" % (f.code, f.line), rel)
                   for f in unmarked if (f.line, f.code) not in marked]
    return hidden, unread


def screen_list(root):
    """(screen count, refusal) of the root's iPhone picture list by bin/screen-check's own reader, or None with no
    list. A refusal gives no count. It reads this root alone and starts nothing."""
    path = os.path.join(SHARED_TOOLS, "screen-check")
    loader = importlib.machinery.SourceFileLoader("screen_check_for_design", path)
    tool = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(tool)
    if not os.path.exists(os.path.join(root, tool.CONFIG)):
        return None
    try:
        return len(tool.read_config(root)["screens"]), ""
    except tool.Stop as err:
        return 0, one_line(str(err))


def probe_design(root):
    files = tracked(root)
    screens = [f for f in files if os.path.splitext(f)[1].lower() in SCREEN_SUFFIXES]
    if not screens:
        return finish("design", [], "n/a - no screen files", 0)
    grades, lines = [], []

    def item(name, grade, why):
        grades.append(grade)
        lines.append("  %s: %s - %s" % (name, grade, why))

    config, why = shoot_config(root)
    if config is None:
        for name in ("screens named", "sizes named", "themes named"):
            item(name, "gap", why)
    else:
        item("screens named", "pass", "%d route(s) in %s" % (len(config["routes"]), SHOOT_CONFIG))
        for key in ("sizes", "themes"):
            item(key + " named", "pass", ("%s in %s" % (config[key], SHOOT_CONFIG)) if key in config else "shoot's default")
    listed = screen_list(root)
    if listed is not None:
        count, why_not = listed
        item("iphone pictures", "gap" if why_not else "pass",
             why_not or "%d screen(s) in .claude/screens-ios.json" % count)
    own, lost = own_screenshot_command(root, files)
    beside = [name for name, text in own if takes_picture(text)] if config is not None else []
    if beside:
        item("screenshot command", "partial", "own command beside %s: %s" % (SHOOT_CONFIG, "; ".join(beside)))
    elif lost and (config is not None or not own):
        item("screenshot command", "unknown", "%s cannot be read" % ", ".join(lost))
    elif config is not None:
        item("screenshot command", "pass", "the shared shoot reads %s" % SHOOT_CONFIG)
    elif own and why.startswith("no "):
        item("screenshot command", "partial", "own command, not the shared shoot: %s" % "; ".join(n for n, _ in own))
    else:
        item("screenshot command", "gap", why if not why.startswith("no ") else "none found")
    tokens = [f for f in files if TOKEN_FILE.match(f.rsplit("/", 1)[-1]) and not TEST_PATH.search(f)]
    sources = [f for f in tokens if not says_generated(read(root, f) or "")]
    if len(sources) == 1:
        item("token file", "pass", "%s%s" % (sources[0], "" if len(tokens) == 1 else ", plus %d generated" % (len(tokens) - 1)))
    elif not sources:
        item("token file", "gap", "no tokens file")
    else:
        item("token file", "partial", "%d token sources: %s" % (len(sources), ", ".join(sources)))
    item("ui copy", *ui_copy_grade(root, files))
    try:
        hidden, unread = hidden_screen_copy(root, files)
    except Exception as err:
        item("ui copy", "unknown", "what hides screen text cannot be read: %s" % one_line(str(err)))
        hidden, unread = [], []
    if unread:
        item("ui copy", "unknown", "what hides screen text cannot be read: %s" % ", ".join(unread))
    for entry, rel in hidden:
        item("ui copy", "gap", "%s hides screen file %s" % (entry, rel))
    if not is_settings(root, live_anchors()):  # claude-settings is the tools' home
        copies = own_shared_tools(root, files)
        for rel in copies:  # the path ends the line, so a reader can take it whole
            grades.append("gap")
            lines.append("  own shared tool: gap - %s" % rel)
        if not copies:
            item("own shared tool", "pass", "no script takes the name of a tool in bin/")
    worst = "out" if "gap" in grades else "unknown" if "unknown" in grades else "partial" if "partial" in grades else "in shape"
    return finish("design", lines, worst, {"in shape": 0, "unknown": 2}.get(worst, 1))


def unread_lines(unread):
    """One `unknown` item line for each file a group needed and could not read."""
    return ["  unreadable file: unknown - %s cannot be read" % rel for rel in unread]


def cited(text, match):
    """True when the cap sits inside a pair of quotes, so the line quotes it."""
    start, end = match.start(), match.end()
    before = text[start - 1] if start else ""
    return before in QUOTES and text[end:end + 1] == QUOTES[before]


def probe_lanecap(root):
    try:
        plans = layout.candidates(root, "plans")
    except (layout.LayoutError, KeyError) as err:
        raise CannotRun(str(err))
    where = [f for f in tracked(root) if f.endswith(".md") and (f.startswith(tuple(p + "/" for p in plans)) or re.search(r"(^|/)[^/]*brief", f, re.I))]
    hits, owned, unread = [], [], []
    for rel in where:
        body = read(root, rel)
        if body is None:
            unread.append(rel)
        for number, text in enumerate((body or "").splitlines(), 1):
            if any(not cited(text, m) for m in LANE_CAP.finditer(text)):
                (owned if OWNER_NAMED.search(text) else hits).append("%s:%d: %s" % (rel, number, text.strip()[:160]))
    lines = ["  guessed cap? %s" % h for h in hits] + ["  owner-named, passes: %s" % h for h in owned] + unread_lines(unread)
    if unread and not hits:
        return finish("lanecap", lines, "unknown - %d brief or plan file(s) cannot be read" % len(unread), 2)
    if hits:
        return finish("lanecap", lines, "out - %d cap(s) to read in %d brief or plan file(s)" % (len(hits), len(where)), 1)
    return finish("lanecap", lines, "in shape - %d brief or plan file(s) read" % len(where), 0)


# Child text that departs from a shared rule, in words. Narrow on purpose: a line that only agrees with a rule has none
# of these, and nor has technical prose ("overrides the parent method", "unlike the shared pool").
# Within one sentence, a cue ("overrides", "instead of", "unlike", "do not apply") beside a shared rule named by a
# qualifier and a rule noun within three words, or by "claude-settings" alone; or "never/not inherited" beside a rule word.
# Two exclusions keep agreeing lines clean. "instead of" followed within two words by copying, restating, repeating or
# pasting is the cite-not-copy wording ("read the record instead of copying it"), so it is no cue; any other "instead of"
# still is. `override` in backticks or after "owner's" names the owner's typed override, so it is no cue.
RULE_NOUN = r"(?:rules?|rulings?|CLAUDE\.md|instructions?)"
SHARED_RULE = re.compile(r"\b(?:global|shared|parent)(?:\W+[\w'-]+){0,2}?\W+" + RULE_NOUN + r"\b"
                         r"|\bclaude-settings\b", re.I)
OVERRIDE_CUE = re.compile(r"(?<!`)(?<!owner's )(?<!owner\u2019s )\boverrid(?:es?|den|ing)\b(?!`)|\boverrode\b"
                          r"|\binstead of\b(?!(?:\W+[\w'-]+){0,2}?\W+(?:copying|restating|repeating|pasting)\b)|\bunlike\b"
                          r"|\b(?:do|does)(?: not|n['\u2019]t)\s+apply\b", re.I)
NOT_INHERITED = re.compile(r"\b(?:never|not|isn['’]t|aren['’]t) inherited\b", re.I)
RULE_WORD = re.compile(r"\b(?:rules?|rulings?|designations?|tiers?|claude-settings)\b|CLAUDE\.md", re.I)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# The end of a plain sentence, with the brackets, quotes and emphasis marks that close over its stop (`first.** Run`).
PLAIN_SENTENCE_END = re.compile(r"""[.!?][)\]"'*_\u201d\u2019]*(?=\s)""")
KNOWN_EXEMPTION = re.compile(r"\bknown exemptions?\b", re.I)
RULE_REF = re.compile(r"\brule:([a-z0-9][a-z0-9-]*)")
ANCHOR_COMMENT = re.compile(r"<!--.*?-->", re.S)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
# Each of these lines starts a unit of its own, so one bullet's exemption never passes another bullet's departure.
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")  # a code span that opens and closes on one line
SPAN_OR_COMMENT = re.compile("<!--|" + CODE_SPAN.pattern)  # whichever starts first, from the left
PRE_BLOCK = re.compile(r" {0,3}<pre(?=[\s>]|$)", re.IGNORECASE)
# A heading and a table row are each one whole unit; the lines after them never join them.
ONE_LINE_UNIT = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)|^\s*\|")
SUPERSEDE_SCOPE = re.compile(r"(^|/)CLAUDE\.md$|^AGENTS\.md$|^\.claude/.+\.md$")
# A second claude-settings checkout may lag a few anchors behind this one, so n/a needs most of them, not all.
NA_SHARE = 0.9


def departs(paragraph):
    for sentence in SENTENCE_END.split(paragraph):
        if SHARED_RULE.search(sentence) and OVERRIDE_CUE.search(sentence):
            return True
        if NOT_INHERITED.search(sentence) and RULE_WORD.search(sentence):
            return True
    return False


def span_open(text):
    """True when `text` ends inside a code span: a run of backticks opened, and no run of the same length closed it."""
    opener = 0
    for run in re.finditer(r"`+", text):
        if not opener:
            opener = len(run.group())
        elif len(run.group()) == opener:
            opener = 0
    return bool(opener)


def fence_after(fence, line):
    """The opener of the code fence that is open after `line`, or None. `fence` is the one open before it."""
    mark = FENCE.match(line)
    if fence:
        # A fence closes on a run of its own character, at least as long, with nothing after it.
        closes = mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence) and not mark.group(2).strip()
        return None if closes else fence
    # A backtick in the rest of the line means the ticks close on it ("```x``` is code."): no fence opens.
    if mark and not (mark.group(1)[0] == "`" and "`" in mark.group(2)):
        return mark.group(1)
    return None


def paragraph_rows(text, rel, span_continues=False):
    """(first line number, last line number, [(line number, stripped line)]) of each paragraph or list item outside a
    code fence. A blank line, a fence, a list item, a table row or a heading ends one; a table row and a heading are each one of their own.
    With `span_continues`, a line that starts inside an open code span joins the unit instead, so a `#` or `-` at the
    start of a line inside a span is code, never a heading. A fence still open at the end of the file makes the group
    unknown: the rest of the file would go unread."""
    found, lines, start, last, fence = [], [], 0, 0, None

    def flush():
        if lines:
            found.append((start, last, list(lines)))
            del lines[:]

    for number, line in enumerate(text.splitlines(), 1):
        opened = fence_after(fence and fence[0], line)
        if fence:
            if not opened:
                fence = None
        elif opened:
            flush()
            fence = (opened, number)
        elif span_continues and lines and line.strip() and span_open(" ".join(t for _, t in lines)):
            last = number
            lines.append((number, line.strip()))
        elif not line.strip():
            flush()
        elif ONE_LINE_UNIT.match(line):
            flush()
            found.append((number, number, [(number, line.strip())]))
        else:
            if LIST_ITEM.match(line):
                flush()
            if not lines:
                start = number
            last = number
            lines.append((number, line.strip()))
    if fence:
        raise CannotRun("%s:%d: a code fence never closes" % (rel, fence[1]))
    flush()
    return found


def paragraph_spans(text, rel, span_continues=False):
    """(first line number, last line number, joined text) of each unit `paragraph_rows` finds."""
    return [(first, last, " ".join(t for _, t in rows)) for first, last, rows in paragraph_rows(text, rel, span_continues)]


def paragraphs(text, rel):
    """(first line number, joined text) of each unit `paragraph_spans` finds."""
    return [(first, unit) for first, _, unit in paragraph_spans(text, rel)]


def live_anchors():
    """The live claude-settings rule anchors, read from this script's own checkout."""
    try:
        live = set(rule_audit.claude_md_anchors(rule_audit.rule_text()))
    except (OSError, ValueError) as err:
        raise CannotRun("rule text: %s" % err)
    if not live:
        raise CannotRun("no live rule anchors in the claude-settings rule files")
    return live


def is_settings(root, live):
    """True when `root` holds its own rule files with at least NA_SHARE of the live anchors: it is claude-settings."""
    try:
        own = set(rule_audit.claude_md_anchors(rule_audit.rule_text(root)))
    except (OSError, ValueError):
        own = set()  # a child holds no rule files
    return len(own & live) >= NA_SHARE * len(live)


def child_units(root, in_scope=None, listing=None, span_continues=False):
    """((file, first line, text) of each unit in the child's rule Markdown, the number of files read). A file
    reached twice is read once. `in_scope`: the paths to read, SUPERSEDE_SCOPE by default. `listing`: the paths to
    pick from, the tracked files by default. `span_continues`: see `paragraph_spans`."""
    units, files = child_unit_spans(root, in_scope, listing, span_continues)
    return [(rel, first, unit) for rel, first, _, unit in units], files


def split_sentences(rows, rel):
    """(first line, last line, text) of each sentence of a paragraph given as `paragraph_rows` rows. A sentence runs from
    the end of the previous `<!-- rule:X -->` anchor comment, or the paragraph's start, to its own anchor; text after the
    last anchor is a sentence of its own. An anchor inside a code span is code and ends nothing (STRIPPED). A unit with
    no anchor is one sentence. In a file of CI_SKILL_FILES, which holds no anchor, an end of a plain sentence
    (PLAIN_SENTENCE_END) ends a sentence too, but not one inside a code span or a comment."""
    joined = " ".join(t for _, t in rows)
    starts, at = [], 0
    for _, text in rows:
        starts.append(at)
        at += len(text) + 1
    ends = [m.end() for m in STRIPPED.finditer(joined) if not m.group("tick") and rule_audit.claude_md_anchors(m.group(0))]
    if rel in CI_SKILL_FILES:
        spans = [m.span() for m in STRIPPED.finditer(joined)]
        plain = (m.end() for m in PLAIN_SENTENCE_END.finditer(joined) if not any(a <= m.start() < b for a, b in spans))
        ends = sorted(set(ends).union(plain))
    if not ends or ends[-1] < len(joined):
        ends.append(len(joined))
    found, begin = [], 0
    for end in ends:
        text = joined[begin:end].strip()
        if text:
            lead = begin + len(joined[begin:end]) - len(joined[begin:end].lstrip())
            found.append((rows[bisect.bisect_right(starts, lead) - 1][0], rows[bisect.bisect_right(starts, end - 1) - 1][0], text))
        begin = end
    return found


def child_unit_spans(root, in_scope=None, listing=None, span_continues=False, sentences=False):
    """Like `child_units`, with each unit's last line: (file, first line, last line, text). `sentences`: a unit is one
    sentence of a paragraph (`split_sentences`), not the whole paragraph."""
    in_scope = in_scope or SUPERSEDE_SCOPE.search
    units, seen = [], set()
    # A symlink is read after the files, so a file reached by both names is reported under its real one.
    for rel in sorted((f for f in (tracked(root) if listing is None else listing) if in_scope(f)),
                      key=lambda f: os.path.islink(os.path.join(root, *f.split("/")))):
        real = os.path.realpath(os.path.join(root, *rel.split("/")))
        if real in seen:
            continue
        seen.add(real)
        text = read(root, rel)
        if text is None:
            raise CannotRun("cannot read %s" % rel)
        for first, last, rows in paragraph_rows(text, rel, span_continues):
            if sentences:
                units.extend((rel, a, b, unit) for a, b, unit in split_sentences(rows, rel))
            else:
                units.append((rel, first, last, " ".join(t for _, t in rows)))
    return units, len(seen)


RULES_DOCS = "docs/rules/"  # a folder of rule files that no layout kind names
# The rule files hand the merge and CI steps to the ci-hygiene skill, so a sentence there states a ruling and can keep
# one its record has dropped. Only these skill files: a citation elsewhere under skills/ does not put a file in scope.
CI_SKILL_FILES = tuple("skills/ci-hygiene/%s.md" % n for n in ("SKILL", "snippets", "merge", "platforms"))


def rule_scope(root):
    """The test of a path in the rule Markdown that restates and aligned read: the supersede files, every docs/rules
    file, each shared rule file (rule_audit.RULE_FILES), CI_SKILL_FILES and the layout's rules folder. A layout that
    cannot be read makes the group unknown: the rule file list would be unknowable."""
    shared = {p.replace(os.sep, "/") for p in rule_audit.RULE_FILES}
    try:
        folder = layout.path(root, "rules").strip("/") + "/"
    except (layout.LayoutError, KeyError, OSError) as err:
        raise CannotRun("the rules folder cannot be found: %s" % type(err).__name__)

    def in_scope(rel):
        return bool(SUPERSEDE_SCOPE.search(rel)) or rel in shared or rel in CI_SKILL_FILES or (
            rel.endswith(".md") and (rel.startswith(RULES_DOCS) or rel.startswith(folder)))

    return in_scope


EXEMPTION_PASSES = "known exemption, passes"  # the line strict counts as a miss: no list grants a child's exemption


CHILD_CITE = re.compile(r"\brule:([a-z0-9]+(?:-[a-z0-9]+)*(?:_[a-z0-9]+)*)(?![\w*<-])")


def retired_names():
    """{old name: new name} of the retired names table in this checkout's GLOSSARY.md."""
    import check_retired_names  # the one home of the table's read
    text = read(os.path.dirname(HERE), check_retired_names.GLOSSARY)
    if text is None:
        raise CannotRun("the claude-settings glossary cannot be read")
    try:
        return {row[0]: row[1] for row in check_retired_names.retired_rows(text)}
    except check_retired_names.Unknown as err:
        raise CannotRun(one_line(err))


def dead_cites(root, live):
    """One line per `rule:<id>` in the child's tracked Markdown, outside a fence, whose id is no live anchor and no anchor
    of the child."""
    own, cites = set(), []
    for rel in tracked(root):
        if not rel.lower().endswith(".md") or ALIGNED_SKIP & set(rel.split("/")[:-1]):
            continue
        if not os.path.exists(os.path.join(root, *rel.split("/"))):  # deleted and not yet committed, or a dead link
            continue
        text = read(root, rel)
        if text is None:
            raise CannotRun("cannot read %s" % rel)
        own.update(rule_audit.claude_md_anchors(text))
        fence = None
        for number, line in enumerate(text.split("\n"), 1):
            if not fence:
                cites += [(name, rel, number) for name in CHILD_CITE.findall(line)]
            fence = fence_after(fence, line)
    dead = [cite for cite in dict.fromkeys(cites) if cite[0] not in live and cite[0] not in own]
    renamed = retired_names() if dead else {}
    return ["  dead cite rule:%s: %s:%d%s" % (name, rel, number, " (now rule:%s)" % renamed[name] if name in renamed else "")
            for name, rel, number in dead]


def probe_supersede(root):
    live = live_anchors()
    if is_settings(root, live):
        print("supersede: n/a - this is claude-settings")
        return 0
    hits, passes = [], []
    units, files = child_units(root, rule_scope(root))
    for rel, number, paragraph in units:
        at, shown, departure = "%s:%d" % (rel, number), paragraph[:160], departs(paragraph)
        if KNOWN_EXEMPTION.search(paragraph):
            # An anchor comment is a definition, never a reference to an exemption.
            named = RULE_REF.findall(ANCHOR_COMMENT.sub("", paragraph))
            if any(n in live for n in named):
                if departure:
                    passes.append("  %s: %s: %s" % (EXEMPTION_PASSES, at, shown))
            elif named or departure:
                # With no id, a child's own lint exemption is not ours: it counts only beside departure wording.
                hits.append("  unknown exemption rule:%s: %s: %s" % (named[0] if named else "?", at, shown))
        elif departure:
            hits.append("  departs, no exemption: %s: %s" % (at, shown))
        for anchor in dict.fromkeys(rule_audit.claude_md_anchors(paragraph)):
            if anchor in live:
                hits.append("  redefines rule:%s: %s" % (anchor, at))
    hits += dead_cites(root, live)
    lines = hits + passes
    if hits:
        return finish("supersede", lines, "out - %d line(s) to read in %d file(s)" % (len(hits), files), 1)
    return finish("supersede", lines, "in shape - %d file(s) read" % files, 0)


# A child unit that copies the text of a claude-settings record. The record text is read live from this script's own
# checkout, so the probe keeps no copy (decision child-cites-not-copies).
HEADING_LINE = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
META_LINE = re.compile(r"^\s*(?:Kind|Plan|Home):")
# One pass, left to right, so a mark inside one span never opens another: a code span (the closer is a run of the same
# length) or an HTML comment. An opener with no closer is plain text. Quoted text is read: a copy in quotes is a copy.
STRIPPED = re.compile(r"(?P<tick>`+)(?!`).*?(?<!`)(?P=tick)(?!`)|<!--.*?-->")
NUMBERED = re.compile(r"\S*\d\S*")
TIME_ZONES = {"utc", "gmt", "cst", "cdt", "est", "edt", "pst", "pdt", "mst", "mdt"}
SHARED_RUN = 5  # words in a row that a unit and a record hold
SHARED_MIN = 12  # shared words that refuse a unit, and at least RESTATES_SHARE of its words
RESTATES_SHARE = 0.5


def plain_words(unit):
    """The lowercase words of `unit` that a comparison reads: no heading, Kind/Plan/Home line, comment, code span,
    number or time zone."""
    if HEADING_LINE.match(unit) or META_LINE.match(unit):
        return []
    words = re.findall(r"[a-z]+", NUMBERED.sub(" ", STRIPPED.sub(" ", unit)).lower())
    return [w for w in words if w not in TIME_ZONES]


def record_index():
    """{word run of SHARED_RUN: [slug of each record that holds it]}, read from the decisions folder of this script's
    own checkout."""
    base = os.path.dirname(HERE)
    try:
        folder = os.path.join(base, *layout.path(base, "decisions").split("/"))
        names = sorted(n for n in os.listdir(folder) if n.endswith(".md"))
    except (OSError, layout.LayoutError, KeyError) as err:
        raise CannotRun("the records folder cannot be read: %s" % type(err).__name__)
    if not names:
        raise CannotRun("the records folder holds no record")
    runs = {}
    for name in names:
        slug = name[:-len(".md")]
        text = read(folder, name)
        if text is None:
            raise CannotRun("cannot read record %s" % slug)
        for _, unit in paragraphs(text, slug):
            words = plain_words(unit)
            for at in range(len(words) - SHARED_RUN + 1):
                holders = runs.setdefault(tuple(words[at:at + SHARED_RUN]), [])
                if slug not in holders:
                    holders.append(slug)
    return runs


def shared_with_records(words, runs):
    """({slug: number of `words` in a run of SHARED_RUN words that record holds}, the number of `words` in such a run
    of any record)."""
    per_record, anywhere = {}, set()
    for at in range(len(words) - SHARED_RUN + 1):
        for slug in runs.get(tuple(words[at:at + SHARED_RUN]), ()):
            per_record.setdefault(slug, set()).update(range(at, at + SHARED_RUN))
            anywhere.update(range(at, at + SHARED_RUN))
    return {slug: len(hit) for slug, hit in per_record.items()}, len(anywhere)


def probe_restates(root):
    if is_settings(root, live_anchors()):
        print("restates: n/a - this is claude-settings")
        return 0
    runs = record_index()
    units, files = child_units(root, rule_scope(root))
    hits = []
    for rel, number, paragraph in units:
        words = plain_words(paragraph)
        per_record, covered = shared_with_records(words, runs)
        if covered < SHARED_MIN or covered < RESTATES_SHARE * len(words):
            continue
        slug = max(sorted(per_record), key=per_record.get)
        hits.append("  copies a record: %s:%d: %d of %d words copy the record %s; name the record, keep only what "
                    "applies to this repo" % (rel, number, covered, len(words), slug))
    if hits:
        return finish("restates", hits, "out - %d line(s) to read in %d file(s)" % (len(hits), files), 1)
    return finish("restates", hits, "in shape - %d file(s) read" % files, 0)


PW_FILE = re.compile(r"(^|/)(\.github/workflows/[^/]+\.ya?ml|action\.ya?ml|(GNU)?[Mm]akefile|[^/]+\.sh"
                     r"|Dockerfile[^/]*|[^/]+\.Dockerfile|[Jj]ustfile|Taskfile[^/]*\.ya?ml|\.devcontainer/[^/]+)$"
                     r"|(^|/)bin/[^/.]+$")  # a shared tool is a script with no extension
BIN_TOOL = re.compile(r"(^|/)bin/[^/.]+$")
PW_APT = re.compile(r"\bplaywright\b[^\n;&|]*\s(--with-deps\b|install-deps\b)")


def python_script(rel, text):
    return rel.endswith(".py") or text.startswith("#!") and "python" in text.split("\n", 1)[0]


def python_tree(rel, text):
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError) as err:
        raise CannotRun("%s does not parse: %s" % (rel, one_line(err)))


def python_strings(rel, text):
    """(line, text) of each string, and of each list or tuple of strings as one command line, that a Python script
    does not only print: not a docstring, and not inside a `print` or a `write` call."""
    tree, found, skipped = python_tree(rel, text), [], set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            skipped.add(node.value)
        elif isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("print", "write"):
            skipped.update(ast.walk(node))
    for node in ast.walk(tree):
        if node in skipped:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found += [(node.lineno, line) for line in node.value.split("\n")]
        elif isinstance(node, (ast.List, ast.Tuple)):
            words = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if len(words) > 1:
                found.append((node.lineno, " ".join(words)))
    return found


def probe_playwright(root):
    files = tracked(root)
    hits, unread, seen = [], [], False
    for rel in files:
        manifest = rel == "package.json" or rel.endswith("/package.json")
        if not (PW_FILE.search(rel) or manifest):
            continue
        body = read(root, rel)
        if body is None:
            import check_glossary  # the one home of what reads as not text
            if not ((".devcontainer/" in rel or BIN_TOOL.search(rel)) and check_glossary.binary(rel, root)):
                unread.append(rel)
            continue
        if manifest:
            try:
                scripts = json.loads(body or "{}").get("scripts") or {}
            except (ValueError, AttributeError):
                continue
            lines = [("script " + k, v) for k, v in scripts.items() if isinstance(v, str)]
        elif BIN_TOOL.search(rel) and python_script(rel, body):
            try:
                lines = python_strings(rel, body)
            except CannotRun:
                unread.append(rel)
                continue
        else:
            lines = list(enumerate(uncommented(body), 1))
        for where, text in lines:
            seen = seen or "playwright" in text
            if PW_APT.search(text):
                hits.append("  apt install: %s:%s: %s" % (rel, where, text.strip()[:160]))
    if hits:
        return finish("playwright", hits + unread_lines(unread), "out - %d install(s) run apt; use actions/playwright-setup" % len(hits), 1)
    if unread:
        return finish("playwright", unread_lines(unread), "unknown - %d file(s) cannot be read" % len(unread), 2)
    return finish("playwright", [], "in shape - no apt step" if seen else "n/a - no Playwright install", 0)


IOS_TARGETS = ("phone", "testflight", "native-check")
WORKFLOW = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")
# The one home of the UI tests' wait bound: each app commits an equal copy of it.
IOS_UI_WAIT = os.path.join(os.path.dirname(HERE), "skills", "ios-apps", "templates", "native", "__APP__UITests",
                           "UIWait.swift.tmpl")
PBXPROJ = re.compile(r"(^|/)[^/]+\.xcodeproj/project\.pbxproj$")
XCODEGEN = re.compile(r"(^|/)project\.yml$")
SWIFT_VERSION = re.compile(r"\bSWIFT_VERSION\s*[:=]\s*\"?([0-9][0-9.]*)")
TOOLS_VERSION = re.compile(r"^//\s*swift-tools-version:\s*([0-9][0-9.]*)", re.M)
MODE_5 = re.compile(r"\bswift(LanguageModes|LanguageVersions)\s*:\s*\[[^\]]*\.v(ersion\(\"?)?5|\.swiftLanguageMode\(\s*\.v5\b")
# A GitHub macOS image label: `macos-<name>`, or `xcode-<number>` or `xcode-latest`. names_macos and macos_images read it.
MACOS_LABEL = r"(?<![\w.-])(macos-[\w.-]+|xcode-(?:\d+|latest)(?![\w.-]))"
# A `runs-on:`, or a matrix `os:` or `labels:` key, at a line's start or in the flow mapping that starts the line. A job
# name is not an image.
MACOS_KEY = re.compile(r"^([ \t]*(?:-[ \t]*)?(?:\{(?:[^{}\n]*,)?[ \t]*)?)(?:runs-on|os|labels)[ \t]*:")
RUNS_ON = re.compile(r"\bruns-on:")
PACKAGE_TESTS = re.compile(r"\bswift\s+test\b|\bmake\s+(\S+\s+)*kit-test\b|\bmake\s+(\S+\s+)*native-check\b")
MAKE_COMPILE = re.compile(r"\bmake\s+(\S+\s+)*(app-build|native-check)\b")
MAKE_UI = re.compile(r"\bmake\s+(\S+\s+)*(ui-test|native-check)\b|\bsim-test\b")
SLOW_TESTS = "slow tests"  # the item's name
UI_ASKED_EVENTS = ("workflow_dispatch", "schedule")  # a run by hand or at a set time, never one per change
UI_SPARED_RUNNERS = ("ubuntu-", "windows-")  # a runner with no Xcode runs no command of the workflow-level `env:`
LABEL_TEST = re.compile(r"contains\(\s*github\.event\.pull_request\.labels\.\*\.name\s*,\s*'[^']*'\s*\)")
# The label that a `labeled` run just added. Only `== 'name'` is read.
ADDED_LABEL_TEST = re.compile(r"(?<![\w.-])github\.event\.label\.name\s*==\s*'[^']+'")
COMPILE_ACTIONS = {"build", "build-for-testing", "test", "archive", "analyze"}
# `${{ env.NAME }}`, `${NAME}` or `$NAME` in a `run:` script.
ENV_REF = re.compile(r"\$\{\{ *env\.(\w+) *\}\}|\$\{(\w+)\}|\$(\w+)")
INFO_FLAGS = {"-version", "-showsdks", "-list", "-showBuildSettings", "-help"}  # xcodebuild prints and builds nothing
TEST_ACTIONS = {"test", "test-without-building"}
UI_BUNDLE = "bundle.ui-testing"
XCSCHEME = re.compile(r"([^/]+\.xcodeproj)/xcshareddata/xcschemes/([^/]+)\.xcscheme$")
# One pass over a project.pbxproj: a quoted string is kept, so a comment opener inside it opens no comment.
PBX_COMMENT = re.compile(r'("(?:\\.|[^"\\])*")|/\*.*?\*/|//[^\n]*', re.S)
PBX_OBJECT = re.compile(r'\{((?:"(?:\\.|[^"\\])*"|[^{}"])*)\}')
PBX_VALUE = r'(?<![\w.])%s\s*=\s*("(?:\\.|[^"\\])*"|[^;\s]+)\s*;'
# A mark that opens or ends a command. Quote marks are read as nothing: a quoted `run:` value and a `bash -c "..."` argument hold
# commands, so `;`, `|`, `&` and a backtick are marks inside quotes too. A parenthesis in quotes is text, as in a simulator name
# (`iPad Pro (12.9-inch)`), unless it closes a `$(` opened in the same quote. A backtick pair is one `$(` and one `)`.
COMMAND_MARKS = {";", "|", "&", "$(", "(", ")", "`"}
PULL_REQUEST = re.compile(r"^\s*(on:\s*\[?[^\n]*\bpull_request\b|pull_request\s*:)", re.M)
PRINTERS = {"echo", "printf"}  # a command that prints its words and runs none of them
STEP_NAME = re.compile(r"^\s*(-\s+)?name\s*:")  # a workflow step's name is text, as in `- name: xcodebuild test (slow)`
MAKE_VAR = re.compile(r"^(?:(?:export|override)\s+)*([A-Za-z_][\w.-]*)\s*(::=|:=|\?=|\+=|=)\s*(.*)$")
MAKE_CONTINUATION = re.compile(r"\\\n[ \t]*")
MAKE_RESOLVE_PASSES = 8  # caps a chain of variables, and a variable that names itself
MAKE_REF = re.compile(r"\$[({]([A-Za-z_][\w.-]*)[)}]")
MAKE_COMMENT = re.compile(r"(?<!\\)#.*")  # Make cuts a `#` comment from an assignment; `\#` is a literal `#`
MAKE_RECIPE_PREFIXES = "@-+"  # a recipe line may open with these: silent, ignore errors, always run
PARAM_DEFAULT = re.compile(r"^\$\{\w+:?[-=]([^}]*)\}$")  # `${XCB:-xcodebuild}`: the default is the command when XCB is unset
MAKE_INCLUDE = re.compile(r"^ *[-s]?include\s", re.M)
MAKE_SHELL_TOOL = r"(?<!\$)\$[({]shell\s.*[)}]"  # a tool a command prints, so it cannot be read
MAKE_UNSET_TOOL = r"(?<!\$)\$[({][A-Za-z_][\w.-]*[)}]"  # left by expand_make_vars: an included file may set it
DEV_TEAM = re.compile(r"\bDEVELOPMENT_TEAM\s*[:=]\s*[\"']?[A-Z0-9]")


def macos_images(text):
    """The macOS image labels in the values of the MACOS_KEY keys of one uncommented workflow. A value is the rest of
    its line, a flow list up to its `]`, or the `- ` items of a block list under the key."""
    lines, labels = text.split("\n"), []
    for at, line in enumerate(lines):
        found = MACOS_KEY.match(line)
        if not found:
            continue
        value, rest = line[found.end():].strip(), iter(lines[at + 1:])
        if value.startswith("["):
            while "]" not in value and (more := next(rest, None)) is not None:
                value += " " + more.strip()
        elif not value:
            column = len(found.group(1))
            items = itertools.takewhile(
                lambda item: not item.strip() or item.lstrip().startswith("- ") and len(item) - len(item.lstrip()) >= column,
                rest)
            value = " ".join(item.strip() for item in items)
        labels += re.findall(MACOS_LABEL, value)
    return labels


def make_recipes(text):
    """{target: recipe text} of a Makefile with comments cut. A rule line may name several targets, and
    may carry its recipe after a `;`."""
    out, names = {}, []
    for line in uncommented(text):
        match = re.match(r"^([\w. -]+?)\s*:(?!=)([^;]*)(;(.*))?$", line)
        if match and not line.startswith("\t"):
            names = match.group(1).split()
            for name in names:
                out.setdefault(name, "")
                if match.group(3):
                    out[name] += match.group(4) + "\n"
        elif line.startswith("\t") and names:
            for name in names:
                out[name] += line + "\n"
        elif line.strip():
            names = []
    return out


def make_prerequisites(text):
    """({target: [prerequisite]}, {target of a rule line with a `/`}) of a Makefile. make_recipes reads no line of the
    second set, so its targets' prerequisites are not read."""
    needs, slashed = {}, set()
    for line in uncommented(text):
        rule = re.match(r"^([\w./ -]+?)\s*::?(?![:=])([^;]*)", line)
        if rule and not line.startswith("\t"):
            names = rule.group(1).split()
            if "/" in rule.group(1):
                slashed.update(names)
                continue
            for name in names:
                needs.setdefault(name, []).extend(word for word in rule.group(2).split() if word != "|")
    return needs, slashed


def shell_words(line, make=False):
    """The words of one line, with COMMAND_MARKS as words of their own. A quote opens after a non-letter, as in `uncommented`:
    a quote after a letter is an apostrophe in text. A `$(` or a backtick opens a substitution, which reads its own quotes
    and ends at its `)` or closing backtick, each a `)` mark. With `make`, the line is a Make recipe: `$(NAME)` is a Make
    variable and stays in its word, and `$$` is the shell's `$`."""
    words, word, quote, opened = [], [], None, []  # `opened`: (kind, quote state before it) of each open `$(`, `(` and backtick
    i = 0
    while i < len(line):
        ch, mark, step = line[i], None, 1
        sub = 3 if make and line.startswith("$$(", i) else 2 if line.startswith("$(", i) else 0
        ref = MAKE_REF.match(line, i) if make and sub == 2 else None
        if ref:
            word.append(ref.group(0))
            i += len(ref.group(0))
            continue
        if make and line.startswith("$$", i) and not sub:
            word.append("$")
            i += 2
            continue
        if ch in "\"'":
            if quote == ch:
                quote = None
            elif quote is None and not (i and line[i - 1].isalnum()):
                quote = ch
            i += 1
            continue
        if sub or ch == "`" and not (opened and opened[-1][0] == "`"):
            mark, step = "$(", sub or 1
            opened.append(("`" if ch == "`" else "$(", quote))
            quote = None
        elif ch == "`" or ch == ")" and quote is None:
            mark = ")"
            if opened and (ch == "`") == (opened[-1][0] == "`"):
                quote = opened.pop()[1]
        elif ch == "(" and quote is None:
            mark = "("
            opened.append(("(", None))
        elif ch in ";|&":
            mark = ch
        if mark:
            words += ["".join(word), mark] if word else [mark]
            word = []
        elif ch.isspace():
            words += ["".join(word)] if word else []
            word = []
        else:
            word.append(ch)
        i += step
    return words + ["".join(word)] * bool(word)


def command_words(text, make=False):
    """The words of each command in `text` (comments already cut), one list per command. A command ends at a
    COMMAND_MARKS mark or the line end. A `$(` or a backtick opens an inner command and keeps the outer group aside,
    restored at the close, so an argument after a substitution stays in its command. `make` reads each line as a Make
    recipe line. A step name line is text."""
    commands = []
    end = commands.append
    for line in text.splitlines():
        group, outer = [], []  # `outer`: (opener, the group set aside at it), innermost last
        for word in [] if STEP_NAME.match(line) else shell_words(line, make):
            if word in ("$(", "(") or (word == "`" and not (outer and outer[-1][0] == "`")):
                outer.append((word, group))
                group = []
            elif word in (")", "`"):
                end(group)
                opener, held = outer.pop() if outer else (None, [])
                group = held if opener in ("$(", "`") else []
            elif word in COMMAND_MARKS:
                end(group)
                group = []
            else:
                group.append(word)
        end(group)
        for _opener, held in reversed(outer):  # a substitution left open at the line end
            end(held)
    return commands


def xcodebuild_runs(text, make=False):
    """The arguments of each `xcodebuild` command in `text` (command_words). A Make recipe prefix (`@`, `-`, `+`) is no
    part of the name, and `${NAME:-xcodebuild}` names xcodebuild."""
    runs = []
    for group in command_words(text, make):
        names = [PARAM_DEFAULT.sub(r"\1", w.lstrip(MAKE_RECIPE_PREFIXES)).rsplit("/", 1)[-1] for w in group]
        if "xcodebuild" in names and not PRINTERS & set(names[:names.index("xcodebuild")]):
            runs.append(group[names.index("xcodebuild") + 1:])
    return runs


def resolve_make_refs(text, values, unset):
    """`text` with each `$(NAME)` or `${NAME}` replaced by its value in `values`, to a fixed point capped at
    MAKE_RESOLVE_PASSES. A name not in `values` gives `unset(match)`."""
    for _ in range(MAKE_RESOLVE_PASSES):
        resolved = MAKE_REF.sub(lambda m: values.get(m.group(1), unset(m)), text)
        if resolved == text:
            break
        text = resolved
    return text


def expand_make_vars(text):
    """`text` of a Makefile with each `$(NAME)` or `${NAME}` that the Makefile sets replaced by its value, so a flag
    passed through a variable reads as the flag. Make's rules hold: a later `=`, `:=` or `::=` replaces, `+=` appends,
    `?=` applies only when the variable is unset, a backslash-continued line is one line, a `#` comment ends the value,
    and an `export` or `override` prefix is read. `:=` and `::=` make a simple variable: its value expands at
    assignment, against the values set so far, and a `+=` on it expands the appended text at once. A chain of
    variables resolves to a fixed point, capped so a variable that names itself ends. Not read: a target-specific
    `target: VAR = value`, a `define` block, `$(VAR:a=b)` substitution, and a value from the environment."""
    values, simple = {}, set()
    for line in MAKE_CONTINUATION.sub(" ", text).splitlines():
        match = MAKE_VAR.match(line)
        if not match:
            continue
        name, op, value = match.groups()
        value = MAKE_COMMENT.sub("", value).replace("\\#", "#").strip()
        if op == "?=" and name in values:
            continue
        if op in (":=", "::=") or op == "+=" and name in simple:
            value = resolve_make_refs(value, values, lambda m: "")  # Make reads an unset variable as empty
        if op in (":=", "::="):
            simple.add(name)
        elif op != "+=":
            simple.discard(name)
        if op == "+=" and name in values:
            value = (values[name] + " " + value).strip()
        values[name] = value
    return resolve_make_refs(text, values, lambda m: m.group(0))


def lacks_diagnostics(text, make=False):
    """True when an `xcodebuild test` run in `text` (comments cut) has no `-collect-test-diagnostics never` pair."""
    for run in xcodebuild_runs(text, make):
        pairs = list(zip(run, run[1:]))
        if TEST_ACTIONS & set(run) and ("-collect-test-diagnostics", "never") not in pairs:
            return True
    return False


def make_or_swift(pattern, script):
    """True when one command of `script` matches `pattern`. The words from a printer on are text."""
    for words in command_words(script):
        printer = next((i for i, w in enumerate(words) if w in PRINTERS), len(words))
        if pattern.search(" ".join(words[:printer])):
            return True
    return False


def tests_package(script):
    """True when a `run:` script runs the package tests."""
    return make_or_swift(PACKAGE_TESTS, script)


def compiles_app(script):
    """True when a `run:` script compiles the app: a make target that does, or an `xcodebuild` that is no info-only call
    and does more than `test-without-building`."""
    return make_or_swift(MAKE_COMPILE, script) or any(
        not INFO_FLAGS & set(run) and ("test-without-building" not in run or COMPILE_ACTIONS & set(run))
        for run in xcodebuild_runs(script))


def unread_command(script):
    """True when a command of `script` is named by a `${{ }}` expression that stayed in it, so what runs is not read."""
    for words in command_words(script):
        first = next((w for w in words if w not in LOOP_KEYWORDS and not ASSIGNMENT.match(w)), "")
        if first.startswith("${{"):
            return True
    return False


def env_values(text, indent):
    """{name: value} of the one-line entries of the `env:` map whose key sits at `indent` spaces."""
    from all_jobs_passed_rules import yaml_scalar
    found = re.search(r"^(?: {%d}| {%d}- )env:[ \t]*\n((?: {%d,}\S.*(?:\n|$)|[ \t]*\n)*)"
                      % (indent, max(indent - 2, 0), indent + 1), text, re.M)
    body = found.group(1) if found else ""
    return {name: yaml_scalar(value) for name, value in re.findall(r"^ *([A-Za-z_]\w*):[ \t]*(\S.*?)[ \t]*$", body, re.M)}


def ready_scripts(text):
    """(scripts, gated, unread) of one uncommented workflow. `scripts`: each `run:` script that can start on a ready
    pull request with no label, with each `env:` value put in place of its name. A job or step whose `if:` depends on an
    output counts. `gated`: (job, script) of each script behind an `if:` that is not read. `unread`: True when the
    `on:`, the jobs or a job's steps have a shape that is not read."""
    events = ci_triggers(text)
    names = ci_job_names(text)
    if events is None:
        return [], [], True
    if "pull_request" not in events:
        return [], [], False
    if names is None:
        return [], [], True
    types = events["pull_request"]
    kinds = [k for k in (CI_EVENT_TYPES[:3] if types is None else types) if k in CI_EVENT_TYPES]
    flows = [(kind, CiWorkflow(text, (kind,), True)) for kind in kinds]
    shared = env_values(text, 0)
    scripts, gated, unread = [], [], False
    for job in names:
        for kind, flow in flows:
            if flow.runs(job, "pull_request", False) is False:
                continue
            steps = flow.steps(job)
            unread = unread or (not steps and re.search(r"^    steps:", flow.block(job), re.M) is not None)
            job_env = {**shared, **env_values(flow.block(job), 4)}
            hidden = flow.job_unread(job, "pull_request", False)
            for step in steps:
                state = flow.step_runs(job, step, "pull_request", False)
                if state is False:
                    continue
                values = {**job_env, **env_values(step, 8)}
                script = strip_heredoc_bodies(ci_script(step))
                script = ENV_REF.sub(lambda m: values.get(m.group(1) or m.group(2) or m.group(3), m.group(0)), script)
                if not script:
                    continue
                if hidden or state is None and flow.step_unread(job, step, "pull_request", False):
                    gated.append((job, script))
                elif script not in scripts:
                    scripts.append(script)
    return scripts, gated, unread


def xcodegen_tests(text):
    """({target: type}, {scheme: [test target]}) read from a project.yml with comments cut. Only the two shapes XcodeGen's
    template writes are read: `type:` under a target, and `test: targets:` as an inline list or `- name` items. Anything else
    is left out, so a run that needs it stays unresolved."""
    targets, schemes = {}, {}
    top = first = entry = test = listing = inner = None  # the open key; the entry's indent and name; the `test:` and `targets:` indents; the indent of an entry's own keys
    for line in text.splitlines():
        if not line.strip():
            continue
        indent, body = len(line) - len(line.lstrip()), line.strip()
        key, _, value = body.partition(":")
        key, value = key.strip("\"'"), value.strip()
        if first is not None and indent > first and inner is None:
            inner = indent
        if indent == 0:
            top, first, entry, test, listing, inner = key, None, None, None, None, None
        elif top not in ("targets", "schemes"):
            continue
        elif first is None or indent == first:
            first, entry, test, listing, inner = indent, key, None, None, None
            if top == "schemes":
                schemes[entry] = []
        elif top == "targets" and key == "type" and indent == inner:  # a `type:` deeper down is a source's
            targets[entry] = value.strip("\"'")
        elif top == "schemes" and key == "test":
            test = indent
        elif top == "schemes" and key == "targets" and test is not None and indent > test:
            listing = indent if not value else None
            if value.startswith("["):
                schemes[entry] = [t.strip().strip("\"'") for t in value.strip("[]").split(",") if t.strip()]
        elif top == "schemes" and listing is not None and indent >= listing and body.startswith("-"):
            item = body[1:].strip()
            schemes[entry].append((item.partition(":")[2].strip() if item.startswith("name:") else item).strip("\"'"))
    return targets, schemes


def xcodeproj_tests(files, texts):
    """[({target: type}, {scheme: [test target]})] of each tracked .xcodeproj, in xcodegen_tests' shape. `texts`:
    {path: text} of each project.pbxproj and shared .xcscheme that could be read. A scheme that does not parse, or
    that names a test plan, is left out, so a run that needs it stays unresolved."""
    out = []
    for pbx in (f for f in files if PBXPROJ.search(f)):
        folder = pbx.rsplit("/", 1)[0]
        targets, schemes = {}, {}
        bare = PBX_COMMENT.sub(lambda m: m.group(1) or " ", texts.get(pbx, ""))
        for block in PBX_OBJECT.findall(bare):
            found = {key: re.search(PBX_VALUE % key, block) for key in ("isa", "name", "productType")}
            if found["isa"] and found["isa"].group(1) == "PBXNativeTarget" and found["name"] and found["productType"]:
                name, kind = (found[key].group(1).strip('"') for key in ("name", "productType"))
                targets[name] = kind.replace("com.apple.product-type.", "")
        for rel in files:
            match = XCSCHEME.search(rel)
            if not match or not rel.startswith(folder + "/") or rel not in texts:
                continue
            try:
                tree = ElementTree.fromstring(texts[rel].encode("utf-8"))
            except ElementTree.ParseError:
                continue
            action = tree.find("TestAction")
            if action is None or action.find("TestPlans") is not None:
                continue
            schemes[match.group(2)] = [ref.get("BlueprintName") for ref in
                                       action.findall("Testables/TestableReference/BuildableReference")]
        out.append((targets, schemes))
    return out


def runs_ui_bundle(args, specs):
    """True when an `xcodebuild test` run may cover a UI-test bundle: it does, or it cannot be resolved (today's gap).
    `-only-testing:<target>` names what runs; with none, the scheme's test targets do (XcodeGen makes a scheme named for each
    target). `specs`: the (targets, schemes) of each iOS project.yml, or with none, of each tracked .xcodeproj. A
    third value False marks a .xcodeproj, where only a shared scheme file says what a scheme tests."""
    only = [a.split(":", 1)[1].split("/")[0] for a in args if a.startswith("-only-testing:")]
    scheme = next((args[i + 1] for i, a in enumerate(args[:-1]) if a == "-scheme"), None)
    verdicts = []
    for targets, schemes, *generated in specs:
        if only:
            names = only
        elif scheme in schemes:
            names = schemes[scheme]
        elif generated != [False] and scheme in targets and targets[scheme] != "application":
            names = [scheme]
        else:
            continue
        if not names or any(n not in targets for n in names):
            continue
        verdicts.append(any(targets[n] == UI_BUNDLE for n in names))
    return not verdicts or any(verdicts)


def runs_ui_tests(text, specs):
    """True when a workflow runs UI tests: a UI make target or `sim-test`, or an `xcodebuild test` that may cover a UI bundle."""
    return bool(MAKE_UI.search(text)) or any(
        TEST_ACTIONS & set(run) and runs_ui_bundle(run, specs) for run in xcodebuild_runs(text))


def ci_job_names(text):
    """The job ids of an uncommented workflow. None when a job line has a shape that is not read."""
    found = ci_block(text, "jobs")
    if found is None or found[0] or not found[1]:
        return None
    names = []
    for line in found[1]:
        if len(line) - len(line.lstrip()) > 2:
            continue
        job = re.fullmatch(r"  ([\w-]+):[ \t]*", line)
        if not job:
            return None
        names.append(job.group(1))
    return names


def ui_starts(text, job, events):
    """The events that start `job` with nobody asking: a push, a queue run, a pull request with no label, or any other
    event that is not read. An `if:` that cannot be read starts it."""
    starts = []
    for event, types in events.items():
        if event in UI_ASKED_EVENTS:
            continue
        if event == "pull_request":
            runs = [(kind, draft) for kind in (CI_EVENT_TYPES[:3] if types is None else types) for draft in (False, True)]
        elif event in ("push", "merge_group"):
            runs = [("checks_requested" if event == "merge_group" else "", False)]
        else:
            starts.append(event)
            continue
        if any(CiWorkflow(text, (kind,), True).runs(job, event, draft) is not False for kind, draft in runs):
            starts.append(event)
    return starts


def slow_ui_tests(text, specs):
    """Why one uncommented workflow runs UI tests where nobody asked for them, or None. Each job is judged alone."""
    if not runs_ui_tests(text, specs):
        return None
    env = ci_block(text, "env")
    shared = env is not None and runs_ui_tests("\n".join([env[0], *env[1]]), specs)
    names = ci_job_names(text)
    flow = CiWorkflow(text)
    # A job ends at the next top-level key, so an `env:` after `jobs:` is not read as the last job's.
    own = [job for job in names or []
           if runs_ui_tests(re.split(r"^\S", flow.block(job), maxsplit=1, flags=re.M)[0], specs)]
    if names is None or not (own or shared):
        return "runs UI tests in a place that no job can be read from"
    if shared:
        from all_jobs_passed_rules import job_key
        own = [job for job in names
               if job in own or not (job_key(flow.block(job), "runs-on") or "").startswith(UI_SPARED_RUNNERS)]
    events = ci_triggers(text)
    if events is None:
        return "runs UI tests, and its `on:` has a shape that is not read" if own else None
    found = ["job %s on %s" % (job, ", ".join(starts)) for job in own for starts in [ui_starts(text, job, events)] if starts]
    return "runs UI tests with nobody asking: %s" % "; ".join(found) if found else None


def ci_exemption(root, files):
    """The CI exemption form of an iOS repo, as (sdk, problem). (None, None): no form. (sdk, None): valid. (None, text): broken.
    `files`: the tracked paths. A form counts only when tracked. A directory or a file that is not UTF-8 JSON is a problem."""
    full = os.path.join(root, *IOS_CI_EXEMPTION.split("/"))
    if not os.path.lexists(full):
        return None, None
    if os.path.isdir(full):
        return None, "%s is a directory, not a form" % IOS_CI_EXEMPTION
    if IOS_CI_EXEMPTION not in files:
        return None, "%s is untracked; add it to git" % IOS_CI_EXEMPTION
    try:
        with open(full, "rb") as handle:
            raw = handle.read().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None, "%s cannot be read as UTF-8 text" % IOS_CI_EXEMPTION
    try:
        form = json.loads(raw)
    except ValueError:
        return None, "%s is not valid JSON" % IOS_CI_EXEMPTION
    if not isinstance(form, dict):
        return None, "%s is not a JSON object" % IOS_CI_EXEMPTION
    bad = [k for k in ("sdk", "reason") if not (isinstance(form.get(k), str) and form[k].strip())]
    if bad:
        return None, "%s: %s must be a non-empty string" % (IOS_CI_EXEMPTION, ", ".join(bad))
    return form["sdk"].strip(), None


def ios_sources(root, files):
    """(the tracked Xcode projects, the XcodeGen specs for iOS, the specs that cannot be read): a repo with one of the
    first two has an iOS app."""
    specs = {f: read(root, f) for f in files if XCODEGEN.search(f)}
    return ([f for f in files if PBXPROJ.search(f)],
            [f for f, text in specs.items() if text is not None and re.search(r"\biOS\b", text)],
            [f for f, text in specs.items() if text is None])


def file_bytes(path):
    """The bytes of the file at `path` with CRLF read as LF, so a checkout's line ends are no difference; None when
    it cannot be read."""
    try:
        with open(path, "rb") as handle:
            return handle.read().replace(b"\r\n", b"\n")
    except OSError:
        return None


def swift_code(source):
    """`source`, a Swift file's text, without its comments and the text of its strings."""
    source = source.replace("\r\n", "\n")
    comments, strings = swift_scan.scan(source)
    kept, done = [], 0
    for start, end in sorted(comments + [span for literal in strings for span in literal.spans]):
        kept.append(source[done:start])
        done = end
    return "".join(kept + [source[done:]])


# The grade of a check that warns and counts nothing.
WARNING_GRADE = "warning"
# Each warning check (a WARNING_GROUPS group, a `warn` hand row, a function that returns WARNING_GRADE) and the roadmap
# step that waits for its verdict, or "verdict: <the recorded one>". The one home of that mapping.
WARNING_STEPS = {
    "fixed-wait": "trial-fixed-wait",
    "github-route": "trial-github-route",
    "presses-never-wait": "trial-presses-never-wait",
    "route-trips": "trial-route-trips",
    "save-tests": "trial-save-tests",
    "screen-requests": "trial-screen-requests",
    "ui-wait": "trial-ui-wait",
    "writing-rule-shown": "trial-writing-rule-shown",
    "start-hooks": "trial-start-hooks",
}


def ui_wait(root, files):
    """(grade, why) of the `ui wait` item, or None for an app with no UI tests: a tracked Swift file whose code names
    XCUIApplication. The grade is `pass` or `warning`, never a miss."""
    swift = [f for f in files if f.endswith(".swift")]
    sources = {f: read(root, f) for f in swift}
    lost = [f for f, source in sources.items() if source is None]
    if not any(source is not None and "XCUIApplication" in swift_code(source) for source in sources.values()):
        return (WARNING_GRADE, "%s cannot be read, so whether the app has UI tests is unknown" % ", ".join(lost)) if lost else None
    home = file_bytes(IOS_UI_WAIT)
    if home is None:
        return WARNING_GRADE, "the template UIWait.swift.tmpl of skill ios-apps cannot be read, so no copy is compared"
    copies = {f: file_bytes(os.path.join(root, *f.split("/"))) for f in swift if f.split("/")[-1] == "UIWait.swift"}
    if not copies:
        return WARNING_GRADE, "the UI tests hold no UIWait.swift; copy the UIWait.swift.tmpl of skill ios-apps"
    off = ["%s %s" % (f, "cannot be read" if data is None else "differs from the template of skill ios-apps")
           for f, data in copies.items() if data != home]
    if off:
        return WARNING_GRADE, "; ".join(off)
    return "pass", "%s equals the template of skill ios-apps" % ", ".join(copies)


# The `github route` item (decision iphone-runs-in-two-places): the label that starts the route, the shared action that
# boots its phone, and the tools that run slow tests or take pictures. MAKE_UI names the make targets that do, and
# macos_images reads the images of a GitHub Mac.
ROUTE_LABEL = "iphone-ci"
ROUTE_ACTION = SETTINGS_REPO + "/actions/sim-boot@"
ROUTE_TOOLS = {"sim-test", "screen-check"}  # a make target of either name counts too
ROUTE_INFO_FLAGS = {"--help", "-h", "--version"}  # a tool asked about itself runs nothing


def route_test(flow, expr, event, label):
    """ci_eval of an `if:` on a run of `event` that added `label` (None: a run by hand), with each named-label test put in."""
    def named(found):
        return str(found.group(0).split("'")[-2].lower() == label)

    expr = ADDED_LABEL_TEST.sub(named, LABEL_TEST.sub(named, CI_FOLD_MARK.sub("", expr)))
    return ci_eval(expr, event, actions=("labeled",))


class RouteRepo:
    """What the github route follows out of a `run:` script: the Makefile's targets and the tracked scripts."""

    def __init__(self, root, files, makefile):
        text = (makefile or "").replace("$(MAKE)", "make").replace("${MAKE}", "make")
        expanded = MAKE_CONTINUATION.sub(" ", expand_make_vars(text))
        self.root, self.files = root, files
        self.recipes, (self.needs, _) = make_recipes(expanded), make_prerequisites(expanded)

    def runs_argument(self, script, number):
        """True when the tracked `script` runs its argument `number` as a command: as `$N` itself, or through a variable
        that a plain assignment (`name=$N`) gave it, in a function or a subshell too."""
        rel = posixpath.normpath(script)
        text = read(self.root, rel) if rel in self.files else None
        held = {"$%d" % number, "${%d}" % number}
        asked = set(held)
        for group in command_words("\n".join(uncommented(text or ""))):
            at = resolve_command(group)
            if at is not None:
                if group[at] in asked:
                    return True
                continue
            # A group with no command word only sets variables. `name=value cmd` sets none for the shell.
            for word in group:
                name, mark, value = word.partition("=")
                if mark and value in held and name.isidentifier():
                    asked |= {"$" + name, "${%s}" % name}
        return False


def route_goals(goals, repo, seen):
    """True when a make goal runs the slow tests or takes the pictures: by its name, or by the recipe of the target or
    of a prerequisite."""
    for goal in goals:
        if goal in ROUTE_TOOLS or MAKE_UI.fullmatch("make " + goal):
            return True
        if goal in seen:
            continue
        seen.add(goal)
        recipe = "\n".join(line.strip().lstrip(MAKE_RECIPE_PREFIXES + " ") for line in repo.recipes.get(goal, "").split("\n"))
        if route_goals(repo.needs.get(goal, []), repo, seen) or route_runs(recipe, repo, seen, make=True):
            return True
    return False


def route_runs(script, repo, seen, make=False):
    """True when a `run:` script, or a Make recipe with `make`, runs the slow tests or takes the pictures. A command that
    only prints, looks a tool up or asks it for help does not."""
    for group in command_words(strip_heredoc_bodies(script), make):
        at = resolve_command(group)
        if at is not None and basename(group[at]) == "compile-queue" and "--" in group[at:]:
            group = group[group.index("--", at) + 1:]
            at = resolve_command(group)
        if at is None:
            continue
        name, args, before = basename(group[at]), group[at + 1:], group[:at]
        if "command" in before and {"-v", "-V"} & set(before) or name in PRINTERS or ROUTE_INFO_FLAGS & set(args):
            continue
        if name in ROUTE_TOOLS:
            return True
        if name == "make":
            if route_goals([word for word in args if not word.startswith("-") and "=" not in word], repo, seen):
                return True
        elif any(basename(word) in ROUTE_TOOLS and repo.runs_argument(group[at], number)
                 for number, word in enumerate(args, 1)):
            return True
    return False


def route_starts(flow, job, events):
    """The (event, label) of each asked start that runs `job` and each job it needs."""
    condition = flow.condition(job)
    if condition is None:
        return []
    starts = []
    if "workflow_dispatch" in events and (not condition or route_test(flow, condition, "workflow_dispatch", None)):
        starts.append(("workflow_dispatch", None))
    # A job that another label starts too is not started by this one.
    if "labeled" in (events.get("pull_request") or ()) and condition \
            and route_test(flow, condition, "pull_request", ROUTE_LABEL) is True \
            and route_test(flow, condition, "pull_request", "another-label") is False:
        starts.append(("pull_request", ROUTE_LABEL))

    def runs(name, event, label):
        expr = None if flow.block(name) is None else flow.condition(name)
        return expr == "" or expr is not None and route_test(flow, expr, event, label) is True

    return [start for start in starts if all(runs(name, *start) for need in flow.needs(job)
                                             for name in (need, *flow.ancestors(need)))]


def route_job(text, job, events, repo):
    """True when `job` of one uncommented workflow is the GitHub route."""
    from all_jobs_passed_rules import step_key
    flow = CiWorkflow(text)
    # A job ends at the next top-level key, as in slow_ui_tests.
    if not macos_images(re.split(r"^\S", flow.block(job), maxsplit=1, flags=re.M)[0]):
        return False
    steps = flow.steps(job)
    for event, label in route_starts(flow, job, events):
        live = [step for step in steps
                if step_key(step, "if") is None or route_test(flow, step_key(step, "if"), event, label) is not False]
        if any(ci_scalar(step_key(step, "uses")).startswith(ROUTE_ACTION) for step in live) \
                and any(route_runs(ci_script(step), repo, set()) for step in live):
            return True
    return False


def github_route(texts, repo):
    """(grade, why) of the `github route` item. `texts`: {workflow: its uncommented text, or None when it cannot be read}.
    The grade is `pass` or `warning`, never a miss."""
    unread = []
    for rel, text in texts.items():
        events = None if text is None else ci_triggers(text)
        jobs = None if text is None else ci_job_names(text)
        if events is None or jobs is None:
            unread.append(rel)
            continue
        for job in jobs:
            if route_job(text, job, events, repo):
                return "pass", "%s: job %s" % (rel, job)
    add = ("no job that the label %s or a hand start runs takes slow tests or pictures to a GitHub Mac through "
           "actions/sim-boot (skill ios-apps, iphone.yml)" % ROUTE_LABEL)
    if unread:
        return WARNING_GRADE, "%s cannot be read, so whether it is the %s route is unknown" % (", ".join(unread), ROUTE_LABEL)
    return WARNING_GRADE, add


def newer_xcode(label):
    """True for a preview image `xcode-<N>` whose Xcode major is greater than the pinned image's."""
    major = label[len("xcode-"):]
    return label.startswith("xcode-") and major.isdigit() and int(major) > IOS_RUNNER_XCODE


def states_sdk(label, text):
    """True when `text` holds the label, whole, and the word SDK."""
    return bool(re.search(r"(?<![\w.-])%s(?![\w-]|\.\w)" % re.escape(label), text) and re.search(r"\bSDK\b", text))


def comment_blocks(text):
    """Each run of adjacent whole-line comments, joined. A `#` after code, a quoted one too, is in no block."""
    lines = (line.strip() for line in text.splitlines())
    return [" ".join(run) for comment, run in itertools.groupby(lines, lambda line: line.startswith("#")) if comment]


def sdk_statement(root, files, flows, label):
    """(file, lost). `file`: the first tracked file that states why the repo picks `label`, else None: one comment block
    of a workflow, or one paragraph of a decision record. `lost`: with no file, those that cannot be read, so one may
    hold the statement."""
    lost = []
    for rel in flows:
        text = read(root, rel)
        if text is None:
            lost.append(rel)
        elif any(states_sdk(label, block) for block in comment_blocks(text)):
            return rel, []
    try:
        homes = tuple(where.strip("/") + "/" for where in layout.candidates(root, "decisions"))
    except layout.LayoutError as err:
        raise CannotRun(str(err))
    for rel in files:
        if not (rel.startswith(homes) and rel.endswith(".md")):
            continue
        text = read(root, rel)
        if text is None:
            lost.append(rel)
            continue
        # Only a record that holds both is split, so another record's open fence does not stop the group.
        if states_sdk(label, text) and any(states_sdk(label, unit) for _, unit in paragraphs(text, rel)):
            return rel, []
    return None, lost


ACTION_FILE = re.compile(r"(^|/)action\.ya?ml$")


def shell_script(path):
    """True when the file's first line is a shell's shebang. A Python or node script is none: its text may only show a run."""
    import check_comment_narration  # lazy: the one home of the interpreter a shebang names
    return check_comment_narration.shebang_word(path) in INLINE_SCRIPT_SHELLS


def probe_ios(root):
    files = tracked(root)
    pbx, specs, lost_specs = ios_sources(root, files)
    if not pbx and not specs:
        if lost_specs:  # an unread project.yml may be an iOS app's
            return finish("ios", unread_lines(lost_specs), "unknown - a project.yml cannot be read", 2)
        return finish("ios", [], "n/a - no iOS app (no project.yml for iOS, no .xcodeproj)", 0)
    grades, lines = [], []
    flows = [f for f in files if WORKFLOW.search(f)]
    packages = [f for f in files if f == "Package.swift" or f.endswith("/Package.swift")]
    scripts = [f for f in files if f == "Makefile" or f.endswith(".sh")]
    # The other files that run a test: a composite action, and a shell script with no .sh name.
    shells = [f for f in files if f not in scripts and f not in flows
              and (ACTION_FILE.search(f) or shell_script(os.path.join(root, *f.split("/"))))]
    makes = [f for f in files if f.endswith(".mk") and not NOT_OWN.search(f)]  # a Makefile includes them
    raw = {f: read(root, f) for f in files if f in pbx or f in flows or f in packages or f in scripts
           or f in shells or f in makes or f == "tools/ios-ship.json" or XCSCHEME.search(f)}
    # A scheme that cannot be read is not named here: a run that needs it stays a `slow tests` gap.
    unread = lost_specs + [f for f, t in raw.items() if t is None and not XCSCHEME.search(f)]

    def item(name, grade, why, reads=(), absent=False):
        """`reads`: the files that could change the line. `absent`: the gap says a thing was found nowhere."""
        lost = [f for f in reads if f in unread]
        if lost and (grade != "gap" or absent):
            grade, why = "unknown", "%s cannot be read" % ", ".join(lost)
        grades.append(grade)
        lines.append("  %s: %s - %s" % (name, grade, why))

    text = {f: "\n".join(uncommented((read(root, f) if f in specs else raw.get(f)) or ""))
            for f in [*specs, *raw]}
    makefile = raw.get("Makefile")
    make = make_recipes(expand_make_vars(makefile or "")) if "Makefile" in files else None
    if "Makefile" in unread:
        for name in ("make targets", "ship path"):
            item(name, "unknown", "Makefile cannot be read")
    elif make is None:
        item("make targets", "gap", "no Makefile with %s" % ", ".join(IOS_TARGETS))
        item("ship path", "gap", "no Makefile, so no phone or testflight target")
    else:
        missing = [t for t in IOS_TARGETS if t not in make]
        item("make targets", "gap" if missing else "pass", "Makefile lacks %s" % ", ".join(missing) if missing else "Makefile has %s" % ", ".join(IOS_TARGETS))
        # The recipes are expanded, so a variable reads as its value. Only an unset SHIP or IOS_SHIP may stand unread.
        wrapped = [t for t, job in (("phone", "install"), ("testflight", "testflight"))
                   if t in make and not re.search(r"((?<![\w-])ios-ship|\$[({](IOS_)?SHIP[)}])\s+%s\b" % job, make[t])]
        tools = [MAKE_SHELL_TOOL] + [MAKE_UNSET_TOOL] * bool(MAKE_INCLUDE.search("\n".join(uncommented(makefile or ""))))
        opaque_tools = [t for t in wrapped if re.search(r"(?:%s)\s+%s\b" % (
            "|".join(tools), "install" if t == "phone" else "testflight"), make[t])]
        wrapped = [t for t in wrapped if t not in opaque_tools]
        if wrapped:
            item("ship path", "gap", "Makefile target does not call ios-ship: %s" % ", ".join(wrapped))
        elif opaque_tools:
            item("ship path", "unknown", "Makefile target calls a tool through a variable that cannot be resolved: %s"
                 % ", ".join(opaque_tools))
        else:
            item("ship path", "pass", "phone and testflight call ios-ship")
    item("project file", "partial" if pbx else "pass",
         "%s is tracked; use a project.yml and XcodeGen" % ", ".join(pbx) if pbx else "XcodeGen: %s" % ", ".join(specs))
    item("kit package", "pass" if packages else "partial",
         "in-repo package: %s" % ", ".join(packages) if packages else "no tracked Package.swift; app logic lives in the app target")
    old = []
    for f in (f for f in pbx + specs if f not in unread):
        versions = sorted(set(SWIFT_VERSION.findall(text[f])))
        old += ["%s: SWIFT_VERSION %s" % (f, v) for v in versions if not v.startswith("6")]
        if not versions:
            old.append("%s: no SWIFT_VERSION, so Xcode builds in Swift 5 mode" % f)
    for f in packages:
        tools = TOOLS_VERSION.search(raw[f] or "")
        if tools and not tools.group(1).startswith("6"):
            old.append("%s: swift-tools-version %s" % (f, tools.group(1)))
        if MODE_5.search(text[f]):
            old.append("%s: language mode 5" % f)
    item("swift 6", "gap" if old else "pass", "; ".join(old) if old else "Swift 6 language mode",
         pbx + lost_specs + packages)
    # The pinned image, or a larger runner of it (macos-26-xlarge).
    images = [(f, r) for f in flows for r in sorted(set(macos_images(text[f])))]
    on_pin = [r for _, r in images if r == IOS_RUNNER or r.startswith(IOS_RUNNER + "-")]
    # One statement of the SDK serves every workflow that names the label.
    found = {r: sdk_statement(root, files, flows, r) for r in sorted({r for _, r in images if newer_xcode(r)})}
    stated = {r: where for r, (where, _) in found.items()}
    hidden = sorted({f for where, lost in found.values() if not where for f in lost})
    floating = ["%s: %s" % (f, r) for f, r in images if r not in on_pin and not stated.get(r)]
    unstated = sorted(r for r, where in stated.items() if not where)
    pinned = any(RUNS_ON.search(text[f]) and macos_images(text[f]) for f in flows)
    exempt_sdk, exempt_problem = ci_exemption(root, files)
    if exempt_problem:
        item("ci runner", "gap", exempt_problem)
    elif floating and hidden and all(newer_xcode(r) for _, r in images if r not in on_pin and not stated.get(r)):
        item("ci runner", "unknown", "%s cannot be read, so the SDK statement for %s may be there"
             % (", ".join(hidden), ", ".join(unstated)))
    elif floating:
        hint = "".join("; to keep %s, say why in one workflow comment block or one decision record paragraph that holds"
                       " %s and the word SDK" % (label, label) for label in unstated)
        item("ci runner", "gap", "; ".join(floating) + " (want %s)%s" % (IOS_RUNNER, hint))
    else:
        passed = ([IOS_RUNNER] if on_pin else []) + ["%s (SDK stated in %s)" % (r, where) for r, where in stated.items()]
        item("ci runner", "pass" if pinned else "gap", "; ".join(passed) if pinned else "no workflow runs on macOS", flows, absent=True)
    on_pr = [f for f in flows if PULL_REQUEST.search(text[f]) and not label_only(text[f])]
    package_wants = (("runs the package tests", tests_package),) * bool(packages)
    compile_wants = (("compiles the app", compiles_app),)
    ready, gated, unshaped, opaque = [], [], [], []
    for f in on_pr:
        found, behind, unsure = ready_scripts(text[f])
        ready += found
        gated += [(f, job, script) for job, script in behind]
        unshaped += [f] * unsure
        opaque += [f] * any(unread_command(script) for script in found + [script for _, script in behind])

    def missing(wants, scripts=ready):
        return ([] if on_pr else ["no pull_request workflow"]) + [
            "no workflow " + what for what, test in wants if not any(test(script) for script in scripts)]

    # A valid form waives the app compile only; the package tests and the pull_request workflow stay required.
    wants = package_wants + (() if exempt_sdk else compile_wants)
    lacks = missing(wants)
    app_compile_missing = bool(exempt_sdk) and not lacks and missing(compile_wants)
    waiting, waiting_unread = False, None
    try:
        waiting = ci_off(root, files)
    except CannotRun as err:
        waiting_unread = str(err)
    if exempt_problem:
        item("ci checks", "gap", exempt_problem)
    elif waiting_unread:
        item("ci checks", "unknown", waiting_unread)
    elif waiting:
        item("ci checks", "known gap", "waits for compliance: private repo, no required check", flows)
    elif lacks and unshaped:
        item("ci checks", "unknown", "%s has a shape that is not read, and %s" % (", ".join(unshaped), "; ".join(lacks)))
    elif lacks and opaque:
        item("ci checks", "unknown", "%s runs a command from an expression that is not read, and %s"
             % (", ".join(opaque), "; ".join(lacks)))
    elif lacks and not missing(wants, ready + [script for _, _, script in gated]):
        jobs = sorted({"%s: job %s" % (f, job) for f, job, script in gated
                       if any(test(script) and "no workflow " + what in lacks for what, test in wants)})
        item("ci checks", "unknown", "%s runs behind an `if:` that is not read, and %s" % (", ".join(jobs), "; ".join(lacks)))
    elif lacks:
        item("ci checks", "gap", "; ".join(lacks), flows, absent=True)
    elif app_compile_missing:
        item("ci checks", "pass", "exempt: %s (app compile waived)" % exempt_sdk)
    else:
        item("ci checks", "pass", "%s on each pull request" % ("package tests and an app compile" if packages else "an app compile"))
    projects = [xcodegen_tests(text[f]) for f in specs] or [
        (targets, schemes, False) for targets, schemes in xcodeproj_tests(files, {f: t for f, t in raw.items() if t is not None})]
    slow = [(f, why) for f in flows for why in [slow_ui_tests(text[f], projects)] if why]
    for f, why in slow:  # a line per workflow
        item(SLOW_TESTS, "gap", "%s %s" % (f, why))
    if not slow:
        item(SLOW_TESTS, "pass", "no UI tests on a push, a queue run or a pull request with no label", flows + lost_specs)
    # Each run of xcodebuild test, split at `&&`, `;` and `|`, needs the flag itself. sim-test adds its own.
    runners = [f for f in files if f in scripts or f in flows or f in shells or f in makes]
    # A .mk file may take the flag from a variable of the Makefile that includes it.
    shared = [line for line in MAKE_CONTINUATION.sub(" ", makefile or "").splitlines() if MAKE_VAR.match(line)]

    def as_run(f):
        body = raw[f] or ""
        if f == "Makefile":
            body = expand_make_vars(body)
        elif f in makes:
            body = "\n".join(expand_make_vars("\n".join(shared + [body])).splitlines()[len(shared):])
        return "\n".join(uncommented(body))

    diag = [f for f in runners if lacks_diagnostics(as_run(f), f == "Makefile" or f in makes)]
    item("test diagnostics", "gap" if diag else "pass",
         "%s runs xcodebuild test without -collect-test-diagnostics never" % ", ".join(diag) if diag
         else "every xcodebuild test run sets -collect-test-diagnostics never", runners)
    ids, overrides = [], []
    if "tools/ios-ship.json" in text:
        try:
            config = json.loads(raw["tools/ios-ship.json"] or "{}")
        except ValueError:
            config = {}
        if isinstance(config, dict):
            # Decision ios-ship-is-one-shared-tool allows a repo override, so it is partial, not a gap.
            overrides += ["tools/ios-ship.json overrides %s" % k for k in ACCOUNT_KEYS if k in config]
    # ios-ship passes the team to xcodebuild itself, so a team in the build files is a copy.
    ids += ["%s sets DEVELOPMENT_TEAM" % f for f in specs + pbx + flows + ["Makefile"] if f in text and DEV_TEAM.search(text[f])]
    named = specs + lost_specs + pbx + flows + ["Makefile", "tools/ios-ship.json"]
    if ids or overrides:
        item("account ids", "gap" if ids else "partial",
             "; ".join(ids + overrides) + "; the default home is ~/.config/ios-ship/account.json", named)
    else:
        item("account ids", "pass", "none in the repo", named)
    waits = ui_wait(root, files)
    if waits:
        grade, why = waits
        if grade == WARNING_GRADE:  # beside the grades, so it changes neither the verdict nor the exit code
            lines.append("  ui wait: warning - %s" % why)
        else:
            item("ui wait", grade, why)
    # Beside the grades too: pass or warning, the item is never counted.
    lines.append("  github route: %s - %s" % github_route(
        {f: None if raw[f] is None else text[f] for f in flows if WORKFLOW.match(f)},
        RouteRepo(root, files, makefile)))
    worst = "out" if "gap" in grades else "unknown" if "unknown" in grades else "partial" if "partial" in grades else "in shape"
    return finish("ios", lines, worst, {"in shape": 0, "unknown": 2}.get(worst, 1))


EXCEL_BOOK = re.compile(r"\.(xlsx|xlsm|xlsb|xlam|xltx|xltm|xls|xla|xlt)$", re.I)
EXCEL_MACRO_BOOK = re.compile(r"\.(xlsm|xlsb|xlam|xltm|xls|xla|xlt)$", re.I)  # the workbooks that can hold macros
# .bas, .frm and .cls also name Basic and LaTeX files, so they count only when they open like a VBA export.
EXCEL_VBA_FILE = re.compile(r"\.(bas|frm|cls)$", re.I)
EXCEL_VBA_HEAD = re.compile(rb"^(VERSION\s+\d+\.\d+(\s+CLASS)?|Attribute\s+VB_Name)\b", re.M)
EXCEL_ACTIONS = ("hidden-starts", "excel-checks")
ACTIONS_DIR = os.path.join(os.path.dirname(HERE), "actions")  # the shared actions; read at call time so a case can point it elsewhere
EXCEL_EXTRAS = ".claude/layout-extras.json"


def is_vba_export(root, rel):
    """True when the file opens like a VBA export, None when it cannot be read. Read as bytes: Excel writes the system ANSI code page, so a UTF-8 read would drop it."""
    try:
        with open(os.path.join(root, *rel.split("/")), "rb") as handle:
            head = handle.read(65536)
    except OSError:
        return None
    return bool(EXCEL_VBA_HEAD.search(head.removeprefix(bytes([0xEF, 0xBB, 0xBF]))))


def excel_kind(root, files):
    """(grade, why, kind) for the declared kind; `kind` is None where no tracked, readable file names one. The extras file
    is read as JSON here, since layout rejects a kind it does not list."""
    full = os.path.join(root, *EXCEL_EXTRAS.split("/"))
    if not os.path.lexists(full):
        return "gap", "no %s naming kind excel" % EXCEL_EXTRAS, None
    if EXCEL_EXTRAS not in files:
        return "gap", "%s is untracked; add it to git" % EXCEL_EXTRAS, None
    text = read(root, EXCEL_EXTRAS)
    try:
        extras = json.loads(text) if text is not None else None
    except ValueError:
        extras = None
    if not isinstance(extras, dict):
        return "unknown", "%s cannot be read as a JSON object" % EXCEL_EXTRAS, None
    kind = extras.get("kind")
    if kind == "excel":
        return "pass", "%s names kind excel" % EXCEL_EXTRAS, kind
    named = kind if isinstance(kind, str) and kind else None
    return "gap", "%s names %s, not excel" % (EXCEL_EXTRAS, "kind %r" % kind if kind is not None else "no kind"), named


def probe_excel(root):
    files = tracked(root)
    vba = {f: is_vba_export(root, f) for f in files if EXCEL_VBA_FILE.search(f)}
    # An unreadable .bas, .frm or .cls may be a VBA export, so it keeps the repo in scope and grades unknown, never n/a.
    unopened = [f for f, found in vba.items() if found is None]
    if not (any(EXCEL_BOOK.search(f) for f in files) or any(vba.values()) or unopened):
        return finish("excel", [], "n/a - no Excel or VBA file", 0)
    grade, why, kind = excel_kind(root, files)
    # A repo of another kind may hold workbooks as data. A VBA export, or a book that can hold macros, keeps it in scope.
    if kind not in (None, "excel") and not (unopened or any(vba.values()) or any(EXCEL_MACRO_BOOK.search(f) for f in files)):
        return finish("excel", [], "n/a - kind %r, no VBA export and no workbook that can hold macros" % kind, 0)
    grades, lines = [], []

    def item(name, grade, why):
        grades.append(grade)
        lines.append("  %s: %s - %s" % (name, grade, why))

    item("kind", grade, why)
    if unopened:
        item("vba files", "unknown", "%s cannot be read, so it may be a VBA export" % ", ".join(unopened))
    flows = [f for f in files if WORKFLOW.search(f)]
    texts = {f: read(root, f) for f in flows}
    unreadable = [f for f, t in texts.items() if t is None]
    body = "\n".join("\n".join(uncommented(t)) for t in texts.values() if t is not None)
    for name in EXCEL_ACTIONS:
        if not os.path.isdir(os.path.join(ACTIONS_DIR, name)):
            item(name, "unknown", "the shared action actions/%s does not exist yet in claude-settings" % name)
        elif re.search(r"\buses:\s*[\"']?%s/actions/%s@" % (re.escape(SETTINGS_REPO), re.escape(name)), body):
            item(name, "pass", "a workflow uses the shared %s action" % name)
        elif unreadable:
            item(name, "unknown", "%s cannot be read, so a use of %s may hide there" % (", ".join(unreadable), name))
        else:
            item(name, "gap", "no workflow uses the shared %s action" % name)
    worst = "out" if "gap" in grades else "unknown" if "unknown" in grades else "in shape"
    return finish("excel", lines, worst, {"out": 1, "unknown": 2}.get(worst, 0))


SCORES = "in shape|partial|out|parent-covered|n/a|unknown|not rolled out"
GRADES = "pass|gap|known gap|" + SCORES  # an item line's grade, as item() in the probes prints it
# A probe's own group line may end at its score ("design: out"), or go on with no " - ".
GROUP_LINE = re.compile(r"^([^:\s-][^:]*): (%s)(?:(?: - | )(.*?))?(?: \(([^()]*)\))?$" % SCORES)
# A name holds a `:` only before a line number. `split_source` reads the source off the end.
ITEM_LINE = re.compile(r"^\s+(?:- )?((?:[^:]|:(?=\d))+): (%s) - (.*)$" % GRADES)
# A finding line with no grade ("  folder src/: neither ..."): the name ends at the first ": ".
FINDING_LINE = re.compile(r"^\s+(?:- )?(.+?): (.*)$")
def closing(text, at):
    """Index of the `)` that closes the `(` at `at`, not counting one the shell would read as quoted or escaped.
    None: no such `)`, or a quote before it is not closed."""
    depth = 0
    for token in re.compile(r"""\\.|'[^']*'|"(?:\\.|[^"\\])*"|[()'"]""").finditer(text, at):
        if token.group() in ("'", '"'):
            return None
        depth += {"(": 1, ")": -1}.get(token.group(), 0)
        if not depth:
            return token.start()
    return None


def split_source(rest):
    """(finding, source) of an item line's tail. The source is a final `(...)` after a space, matched to its own `(`.
    A `ran` source after a quote is matched forward by `closing`, since a command may quote a lone parenthesis.
    No such group: (rest, None)."""
    split = rest, None
    if rest.endswith(")"):
        depth = 0
        for at in range(len(rest) - 1, 0, -1):
            depth += {")": 1, "(": -1}.get(rest[at], 0)
            if not depth:
                if rest[at - 1] == " ":
                    split = rest[:at - 1], rest[at + 1:-1]
                break
    ran = rest.find('" (ran ')
    if ran >= 0:
        end = closing(rest, ran + 2)
        if end == len(rest) - 1:
            return rest[:ran + 1], rest[ran + 3:-1]
        # A command that does not close, or text after it, leaves no `ran` source.
        if end is None or (split[1] or "").startswith("ran "):
            return rest, None
    return split


def scorecard(root):
    """Rewrite the one scorecard file from the group lines on stdin. Each item line belongs to the group
    line above it, as a probe prints it and as the skill writes it; an item above any group line is a note."""
    rows, notes, group = [], [], None

    def item_row(name, line):
        graded = ITEM_LINE.match(line)
        if graded:
            return ("%s: %s" % (name, graded.group(1)), graded.group(2)) + split_source(graded.group(3))
        finding = FINDING_LINE.match(line)
        return ("%s: %s" % (name, finding.group(1)), "finding", finding.group(2), None)

    # The probes write UTF-8 (main), so the pipe is read as UTF-8 too, not in the locale codec.
    for line in sys.stdin.buffer.read().decode("utf-8", errors="replace").splitlines():
        found = GROUP_LINE.match(line)
        if found:
            group = found.group(1)
            rows.append((group, found.group(2), found.group(3) or "", found.group(4)))
        elif ITEM_LINE.match(line) or FINDING_LINE.match(line):
            if group is None:
                notes.append(line.strip())
            else:
                rows.append(item_row(group, line))
        elif line.strip():
            notes.append(line.strip())
    if not rows:  # an empty or failed pipe must not replace the readings with an empty table
        raise CannotRun("no group line came in on stdin, so the scorecard is left as it was")
    text = "# Compliance scorecard\n\nRewritten in place on each run by compliance-check.\n\n"
    text += "| Group | Score | Gold standard | Gap | Source |\n| --- | --- | --- | --- | --- |\n"
    for name, score, gap, source in rows:
        cells = [c.replace("|", "\\|") for c in (name, score, "in shape", gap, source or "none cited")]
        text += "| " + " | ".join(cells) + " |\n"
    if notes:
        text += "\n## Notes\n\n" + "".join("- %s\n" % n for n in notes)
    try:
        rel = layout.path(root, "scorecard")
    except layout.LayoutError as err:
        raise CannotRun(str(err))
    target = os.path.join(root, *rel.split("/"))
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    except OSError as err:
        raise CannotRun(str(err))
    return finish("scorecard", [], "wrote %s (%d row(s), %d note(s))" % (rel, len(rows), len(notes)), 0)


# The word in a problem line of check_glossary, taken from its fixed tail: a message that quotes `uses 'x'` earlier is not read as the word.
WORD_HIT = re.compile(r"\buses '([^']+)'; the glossary name is")


def glossary_commit(root):
    """Short sha of the claude-settings commit that holds the glossary read, or None."""
    try:
        done = _nowindow.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True)
    except OSError:
        return None
    return done.stdout.decode().strip()[:7] if done.returncode == 0 and done.stdout.strip() else None


def glossary_uncommitted(root, name):
    """True when the glossary file differs from HEAD in `root`, or is untracked. False when git cannot say."""
    return bool(ruled_store.uncommitted_paths(root, [name]))


def late_old_notes(root, files):
    """[(old notes file, line number)] of each line that file holds at HEAD and did not hold in the commit that brought
    the child's first one-file note. Raises check_record_slugs.Unknown when the history cannot be read."""
    import check_record_slugs as slugs
    old = layout.candidates(root, "debt-notes")
    present = [rel for rel in old if rel in files]
    if not present:
        return []
    if git_reads.is_shallow(root) is not False:
        raise slugs.Unknown("a shallow clone, or git cannot say: the history of the notes folder cannot be read")
    folders = tuple(folder + "/" for folder in layout.candidates(root, "notes"))
    first = None
    # A note has landed when it is on main, so main's own line of history is read before a branch's.
    for ref in ("origin/main", "HEAD"):
        log = slugs.git_text(root, "-c", "core.quotepath=false", "log", ref, "--first-parent", "--reverse", "--no-renames",
                             "--diff-filter=A", "--name-only", "--format=%x01%H", "--", *folders)
        commit = None
        for line in log.splitlines():
            if line.startswith("\x01"):
                commit = line[1:]
            elif any(slugs.note_files([line], folder) for folder in folders):
                first = commit
                break
        if first:
            break
    if not first:
        return []
    held = collections.Counter()
    # The roll-out moves the file, and a moved line is not a new one: the old path counts at `first` too.
    before = dict.fromkeys(old + (layout.legacy("debt-notes"),))
    for rel in slugs.git_names(root, "ls-tree", "-z", "--name-only", first, "--", *before):
        held.update(slugs.show(root, first, rel))
    seen, late = collections.Counter(), []
    for rel in present:
        for number, line in enumerate(slugs.show(root, "HEAD", rel), 1):
            seen[line] += 1
            if line.strip() and seen[line] > held[line]:
                late.append((rel, number))
    return late


def probe_slugs(root):
    try:
        import check_record_slugs  # the one home of the slug rule and of how the added files are read
        dirs = check_record_slugs.record_dirs(root) + (check_record_slugs.note_dir(root),)  # a note file is a slug too
        check_record_slugs.added(root)  # no origin/main is unknown: the history below is read from it
        every = check_record_slugs.tracked(root)
        old = layout.candidates(root, "debt-notes")
    except ImportError as err:
        raise CannotRun("check_record_slugs: %s" % err)
    except (layout.LayoutError, check_record_slugs.Unknown) as err:
        raise CannotRun(str(err))
    lines = ["  %s: gap - slug over %d characters" % (f, check_record_slugs.MAX)
             for f in check_record_slugs.too_long(every, dirs)]
    why = None
    try:
        lines += ["  %s:%d: gap - added or edited after the notes folder came" % at for at in late_old_notes(root, every)]
    except check_record_slugs.Unknown as err:
        why = one_line(err)
    if why and lines:  # graded, so that `strict` counts it beside the gaps
        lines.append("  %s: unknown - %s" % (old[0], why))
        return finish("slugs", lines, "out", 1)
    if why:
        return finish("slugs", [], "unknown - " + why, 2)
    if lines:
        return finish("slugs", lines, "out", 1)
    records = any(f.startswith(dirs) and f.endswith(".md") and f not in old and posixpath.basename(f) != "README.md"
                  for f in every)
    return finish("slugs", [], "in shape" if records else "n/a", 0)


def hooks_of(path, text, side):
    """The `.hooks` of a settings.json `text` as a dict. `path` and `side` name it in a refusal."""
    try:
        doc = json.loads(text.lstrip("\ufeff"))
    except ValueError as err:
        raise CannotRun("%s settings.json is not JSON: %s (%s)" % (side, err, path))
    hooks = doc.get("hooks", {}) if isinstance(doc, dict) else None
    if not isinstance(hooks, dict):
        raise CannotRun("%s settings.json has no `hooks` object (%s)" % (side, path))
    return hooks


def probe_hooks(root):
    clone_path = os.path.join(root, "settings.json")
    if not os.path.lexists(clone_path):
        return finish("hooks", [], "n/a - no settings.json in the clone", 0)
    clone_text = read(root, "settings.json")
    if clone_text is None:
        raise CannotRun("clone settings.json cannot be read as UTF-8 (%s)" % clone_path)
    # The live file is the one install.sh writes: <CLAUDE_CONFIG_DIR>/settings.json, else ~/.claude/settings.json.
    live_path = os.path.join(config_dir(), "settings.json")
    live_name = live_path if os.environ.get("CLAUDE_CONFIG_DIR") else "~/.claude/settings.json"
    try:
        with open(live_path, encoding="utf-8") as handle:
            live_text = handle.read()
    except (OSError, UnicodeDecodeError) as err:
        raise CannotRun("live settings.json cannot be read: %s" % err)
    # SessionStart is dropped: a cloud install rewrites it.
    pretty = lambda hooks: json.dumps({event: body for event, body in hooks.items() if event != "SessionStart"},
                                      indent=2, sort_keys=True).splitlines()
    diff = list(difflib.unified_diff(pretty(hooks_of(clone_path, clone_text, "clone")),
                                     pretty(hooks_of(live_path, live_text, "live")),
                                     "clone", "live", lineterm=""))
    # The clone is the trusted copy: install.sh writes the live file from it.
    trusts = "  trusts: clone (%s); live (%s) is the copy checked" % (clone_path, live_name)
    if not diff:
        return finish("hooks", [trusts], "in shape", 0)
    return finish("hooks", [trusts] + ["  " + line for line in diff], "out", 1)


HOOK_SETTINGS = ".claude/settings.json"
INLINE_FLAGS = {"-c", "--eval", "--print"}  # an interpreter's flag whose next word is the script's text
INLINE_FLAGS_BUT_SHELLS = INLINE_FLAGS | {"-e", "-p"}  # to a shell these two are options, and a script file follows
ANCHORED = ("/", "~", "$", "`")  # a path that starts so does not hang on the current folder, or cannot be read


def ci_unwrap(words):
    """`words` without each leading `xvfb-run` or `stdbuf` and its flags: wrappers that `resolve_command` does not see
    through."""
    while words and basename(words[0]) in ("xvfb-run", "stdbuf"):
        name, at = basename(words[0]), 1
        takes = WORKFLOW_WRAPPERS.get(name) or WRAPPER_VALUE_FLAGS[name]
        while at < len(words) and words[at].startswith("-"):
            at += 2 if words[at] in takes else 1
        words = words[at:]
    return words


def script_runs(command, moves=()):
    """(the `cd` targets before it, the script word, the words after it, True for the command word itself, or None for
    the file of a `-m` module) of each script that shell text `command` runs. A `cd` with no target is the target ""."""
    moves = list(moves)
    for segment in shell_segments(command, False):
        tokens = segment_tokens(strip_redirections(segment))
        if tokens is None:
            raise CannotRun("a hook command does not parse as shell (%s)" % HOOK_SETTINGS)
        tokens = ci_unwrap(tokens)
        inner = nested_script(tokens)  # before the command word: `env -S STRING` names none
        if inner:
            yield from script_runs(inner, moves)
            continue
        at = resolve_command(tokens)
        if at is None:
            continue
        word, program = basename(tokens[at]), GLUED_OPEN.sub("", tokens[at])
        if word in CD_WORDS:
            moves.append(next((t.rstrip(")") for t in tokens[at + 1:] if not t.startswith("-")), ""))
            continue
        if "/" in program:
            yield tuple(moves), program.rstrip(")"), tokens[at + 1:], True
        rest = tokens[at + 1:]
        if word in ("source", "."):
            if rest:
                yield tuple(moves), rest[0].rstrip(")"), rest[1:], False
        elif word in FG_INTERPRETERS | INLINE_SCRIPT_SHELLS or SCRIPT_INTERPRETER.match(word):
            operand = _script_operand(tokens, at)
            before = rest[:rest.index(operand)] if operand in rest else rest
            # A lone `-` before it reads the script from stdin, and an inline flag holds the script in the command.
            inline = INLINE_FLAGS if word in INLINE_SCRIPT_SHELLS else INLINE_FLAGS_BUT_SHELLS
            if operand and "-" not in before and not inline.intersection(before):
                after = rest[rest.index(operand) + 1:] if operand in rest else []
                # `_script_operand` spells a module as its file, a word that the command does not hold.
                module = operand not in rest and operand.endswith(".py") and not {"$", "`"}.intersection(operand)
                yield tuple(moves), operand.rstrip(")"), after, None if module else False


ANCHORED_PYTHONPATH = re.compile(r"\bPYTHONPATH=[\"']?[/~$`]")


def relative_scripts(command, files, folder=""):
    """The files of `files` that shell text `command` runs by a relative path. `folder` is the folder it starts in, None
    when that is not one of the tree. A `cd` that leaves the tree for a place a relative path may be right in ends the
    read of what follows it."""
    found = []
    for moves, script, _, runs in script_runs(command):
        if runs is None and ANCHORED_PYTHONPATH.search(command):  # a `-m` module found through an anchored path
            continue
        if folder is None or any(not target or target.startswith(ANCHORED) for target in moves):
            continue
        if not script or script.startswith(ANCHORED):
            continue
        rel = posixpath.normpath(posixpath.join(folder, *moves, script))
        if rel in files:
            found.append(rel)
    return found


def hook_commands(hooks):
    """(event, shell text) of each command hook. A shape that is not Claude Code's raises CannotRun."""
    bad = CannotRun("`hooks` is not the settings.json hook shape (%s)" % HOOK_SETTINGS)
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            raise bad
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                raise bad
            for hook in group["hooks"]:
                if not isinstance(hook, dict) or not isinstance(hook.get("type"), str):
                    raise bad
                if hook["type"] != "command":
                    continue
                command, args = hook.get("command"), hook.get("args")
                if not isinstance(command, str):
                    raise bad
                if args is not None:  # the exec form: the words as they stand, no shell
                    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
                        raise bad
                    command = shlex.join([command] + args)
                yield event, command


def probe_hookpaths(root):
    files = set(tracked(root))
    if HOOK_SETTINGS not in files:
        return finish("hookpaths", [], "in shape - no tracked %s" % HOOK_SETTINGS, 0)
    text = read(root, HOOK_SETTINGS)
    if text is None:
        raise CannotRun("%s cannot be read as UTF-8" % HOOK_SETTINGS)
    items = []
    for event, command in hook_commands(hooks_of(os.path.join(root, HOOK_SETTINGS), text, "child")):
        items += ['  %s: %s is run by a relative path; run it through a run-hook.sh named by "$CLAUDE_PROJECT_DIR" '
                  "(skill compliance-check, run-hook.sh)" % (event, script)
                  for script in dict.fromkeys(relative_scripts(command, files))]
    if items:
        return finish("hookpaths", items, "out - %d relative script path(s) in hook commands" % len(items), 1)
    return finish("hookpaths", [], "in shape", 0)


# strict sets it: a `words` run with a base reads added lines only, so strict reads the retired names over the whole tree.
RETIRED_WHOLE_TREE = False
RETIRED_DETAIL = "retired name; use "  # ends the item line of a retired name, which strict counts one each
CHILD_CODE = (".py", ".zsh", ".psm1", ".swift", ".kt", ".java", ".c", ".h", ".m", ".mm", ".cpp", ".cs", ".go", ".rs",
              ".rb", ".php", ".lua", ".sql", ".html", ".css", ".scss", ".vue", ".svelte", ".astro", ".bas", ".cls", ".frm")
CHILD_RULES = re.compile(r"(^|/)CLAUDE\.md$|(^|/)\.claude/rules/")
CHILD_LEFT = re.compile(r"(^|/)(docs|records)/")  # prose of the past, beside what nobody writes by hand
OWNER_TIMED = re.compile(r"\bowner\b[^.]*\b\d{1,2}:\d{2}\b", re.I)  # a cite by time of day, beside OWNER_NAMED's date
DOUBLE_QUOTED = re.compile('"[^"]*"|\u201c[^\u201d]*\u201d')  # never a single quote: an apostrophe opens none


def retired_cut(line):
    """`line` without what may keep a retired name: a marked line, and the owner's quoted words. The cite of the owner
    stands outside the quotes, so a string that only holds his name keeps nothing."""
    if "glossary-ok" in line:
        return ""
    outside = DOUBLE_QUOTED.sub(" ", line)
    return outside if OWNER_NAMED.search(outside) or OWNER_TIMED.search(outside) else line


def retired_in_child(home, parent):
    """[(old name, path, line or "-", detail)] of the retired names of the glossary in `parent`, over the code files and
    the rule files of `home`."""
    import check_comment_narration  # the one home of the interpreter a shebang names
    import check_glossary  # the one home of the script suffixes
    import check_retired_names  # the one home of the retired-names table and its scan

    def keep(rel):
        if CHILD_RULES.search(rel):
            return True
        if CHILD_LEFT.search(rel) or not hand_written(home, rel):
            return False
        name = rel.rsplit("/", 1)[-1]
        suffix = os.path.splitext(name)[1].lower()
        if suffix in CHILD_CODE or suffix in check_glossary.SCRIPT or name in ("Makefile", "GNUmakefile", "makefile"):
            return True
        return not suffix and check_comment_narration.shebang_word(os.path.join(home, *rel.split("/"))) is not None

    try:
        rows, table_hits, _ = check_retired_names.scan(home, parent, keep, retired_cut)
    except check_retired_names.Unknown as why:
        raise CannotRun(str(why))
    new = {old: name for old, name, _ in rows}
    return [(old, rel, "-" if line is None else str(line), RETIRED_DETAIL + new[old].strip('"'))
            for old, rel, line in table_hits]


def probe_words(root):
    try:
        import check_glossary  # the one home of the retired words and of how a name is read
    except ImportError as err:
        raise CannotRun("check_glossary: %s" % err)
    text = check_glossary.read(check_glossary.GLOSSARY)
    if text is None:
        raise CannotRun("%s cannot be read beside lint/check_glossary.py" % check_glossary.GLOSSARY)
    table = check_glossary.rows(text)
    if not table:
        raise CannotRun("%s has no rows under '%s'" % (check_glossary.GLOSSARY, check_glossary.SECTION))
    found, unread, files = [], [], tracked(root)
    child = read(root, "GLOSSARY.md") if "GLOSSARY.md" in files else None  # the child's own domain terms, in its root
    if "GLOSSARY.md" in files and child is None:  # an unread child glossary hides each clash: unknown, not clean
        raise CannotRun("the child's GLOSSARY.md cannot be read as UTF-8")
    spans = check_glossary.child_spans(check_glossary.rows(child.lstrip("\ufeff")), table) if child else []
    import check_record_slugs  # the one home of the record and notes folders
    try:
        folders = check_record_slugs.record_dirs(root) + (check_record_slugs.note_dir(root),)
    except layout.LayoutError as err:
        raise CannotRun("the record folders cannot be found: %s" % err)
    held = set(files)

    def recorded(slug):  # a tracked record, cited by its name
        return check_glossary.record_slug(slug, folders, held.__contains__)

    clashes = check_glossary.child_clashes(child.lstrip("\ufeff"), table) if child else []

    def add(rel, line, problem, detail):
        word = WORD_HIT.search(problem)
        item = (word.group(1) if word else "?", rel, line, " ".join(detail.split()))  # a message may hold a newline
        if item not in found:
            found.append(item)

    for line, term, problem in clashes:  # a child term that defines a claude-settings term again
        found.append((term, "GLOSSARY.md", line, problem))
    deadline = time.monotonic() + WORDS_DEADLINE

    def tick():
        if time.monotonic() > deadline:
            raise DeadlineHit()

    class NoBase(Exception):
        pass

    def no_base(why):  # check_glossary.unknown_exit would end this process
        raise NoBase(why)

    top = git_ok(root, "rev-parse", "--show-toplevel")  # the check reads a change from the repo top, as a path of it
    top = top.stdout.decode("utf-8", "replace").strip() if top and top.returncode == 0 else ""
    real_root, real_exit = check_glossary.ROOT, check_glossary.unknown_exit
    # the check's git and reads now run in the child's repo top: a root below it still reads the whole change
    check_glossary.ROOT, check_glossary.unknown_exit = top or root, no_base
    check_glossary._RUN.clear()
    check_glossary.tick = tick  # the check calls it inside its name loop, so one giant file cannot outrun the deadline
    current, done = None, 0
    try:
        # (path, read its path, read it now, its text, its added lines): a child with a merge base is read on what
        # its change adds, as check_glossary.main reads it; one with none is read whole.
        try:
            check_glossary.tips()
            diff = True
        except NoBase:
            diff = False
        try:
            if diff:
                scope, unknown = check_glossary.added_lines()
                committed, more = check_glossary.committed_lines()
                if unknown + more:
                    raise CannotRun(unknown[0] if unknown else more[0])
                units = [(rel, True, False, None, None) for rel in check_glossary.added()]
                units += [(rel, False, True, None, lines) for rel, lines in sorted(scope.items())]
                units += [(rel, False, False, text, lines) for rel, text, lines in committed
                          if not (scope.get(rel) == lines and read(top, rel) == text)]
            else:
                units = [(rel, True, True, None, None) for rel in files]
            names = list(dict.fromkeys(unit[0] for unit in units))  # each file once, for the deadline count
            home = top if diff else root  # a path of the diff is relative to the repo top
        except NoBase as err:
            raise CannotRun(str(err))
        for rel, by_path, read_now, body, lines in units:
            current, done = rel, names.index(rel)
            tick()
            if by_path:
                for problem in check_glossary.path_problems(rel, table, spans):  # "<path> uses '<word>'; ..."
                    add(rel, "-", problem, problem[len(rel):].strip())
            if read_now:
                body = read(home, rel)
                if body is None:
                    if diff and rel in check_glossary.untracked() and not check_glossary.binary(rel):
                        # new work that no read can judge: unknown, as the check says, never clean
                        raise CannotRun("%s is untracked and cannot be read as text" % rel)
                    unread.append(rel)
                    continue
            if body is None or rel.startswith(check_glossary.SKIP_CODE):
                continue
            if body.startswith("\ufeff"):  # the check's own read uses utf-8-sig; a BOM would fail the Python parse
                body = body[1:]
            try:
                problems = check_glossary.code_problems(rel, body, table, lines, spans, prose=False, recorded=recorded)
            except SyntaxError as err:
                raise CannotRun("%s does not parse (%s)" % (rel, err.msg))
            for problem in problems:  # "<rel>:<line>: <where> uses '<word>'; ..."
                line, _, detail = problem[len(rel) + 1:].partition(": ")
                add(rel, line, problem, detail)
    except DeadlineHit:
        raise CannotRun("stopped at %s, %d of %d read" % (current, done, len(names)))
    finally:
        check_glossary.tick = None
        check_glossary.ROOT, check_glossary.unknown_exit = real_root, real_exit
        check_glossary._RUN.clear()
    if not diff or RETIRED_WHOLE_TREE:
        retired = retired_in_child(home, real_root)
        named = {(word.casefold(), rel, str(line)) for word, rel, line, _ in retired}
        found = [item for item in found if (item[0].casefold(), item[1], str(item[2])) not in named] + retired
    note = "unread: %d files, %s" % (len(unread), cut_list.joined(unread, 3))
    if not files:
        raise CannotRun("no tracked files")
    if not diff and len(unread) == len(files):
        raise CannotRun("no tracked file could be read (%s)" % note)
    sha = glossary_commit(check_glossary.ROOT)
    stale = glossary_uncommitted(check_glossary.ROOT, check_glossary.GLOSSARY)
    lines = ["  %s: %s:%s %s" % item for item in found]
    lines.append("glossary read at %s of claude-settings%s" % (sha or "an unknown commit", " (uncommitted)" if stale else ""))
    if unread:
        lines.append(note)
    if found:
        return finish("words", lines, "out", 1)
    return finish("words", lines, "in shape", 0)


# The aligned group: a record and each rule unit that cites it change together in a pull request, or the PR body says why
# not (decision child-cites-not-copies). It reads one `git diff` and the files on disk, so it starts no other process.
RULES_CHECKED = re.compile("^Rules checked: (\\S+) \u2014 no change$")  # one line per record, in the PR body
RULES_CHECKED_LINE = "Rules checked: %s \u2014 no change"  # the line RULES_CHECKED reads, for one record
LINES_BASE = "origin/main"  # the base of the lines mode when --base is not given
HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
HOME_LINE = re.compile(r"^\s*Home:(.*)$", re.M)
# Folders at any depth that hold vendored or tool files, never this repo's rule files: a CLAUDE.md a package ships
# there is not a rule of this repo, and an unclosed fence in it must not make the group unknown. .claude/worktrees
# (other checkouts of this repo) is skipped beside them.
ALIGNED_SKIP = {".git", "node_modules", ".venv", "venv", "site-packages"}


def walk_failed(err):
    raise CannotRun("a folder cannot be read: %s" % err.filename)


def walked(root):
    """Every file path under `root`, `/` separated, outside ALIGNED_SKIP. A walk, not `git ls-files`, so the group makes
    no second git call. A folder the walk cannot list makes the group unknown: a rule file in it would go unread."""
    found = []
    for base, dirs, files in os.walk(root, onerror=walk_failed):
        where = os.path.relpath(base, root).replace(os.sep, "/")
        dirs[:] = sorted(d for d in dirs if d not in ALIGNED_SKIP and not (where == ".claude" and d == "worktrees"))
        found.extend(name if where == "." else where + "/" + name for name in files)
    return found


def diff_changes(root, base, head):
    """({path: the head-side line numbers the pull request changes}, {path: [(head start, head count, [the text of each
    line the hunk removes])]}), from one `git diff` of base...head. A path with no line (a binary file, a mode change)
    is left out. A deletion marks the lines either side of it. A hunk is read by its counts, so a changed line that
    starts `+++ ` or `@@ ` is no header. A deleted file takes its old path. Departs from the parser of lint/stale_cites.py (`added_markdown_lines`): that one
    keeps added .md lines only, from its own git start, and imports the hooks; this group also needs the removed
    lines and the deletion marks, from the one read."""
    if base.startswith("-") or head.startswith("-"):
        raise CannotRun("BASE_SHA or HEAD_SHA is not a commit name")
    done = git_ok(root, "-c", "core.quotePath=false", "diff", "--unified=0", "--no-renames", "--no-color",
                  "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/", "%s...%s" % (base, head), "--")
    if done is None or done.returncode != 0:
        raise CannotRun("the diff %s...%s cannot be read: in CI, check out with `fetch-depth: 0` so the PR base is there" % (base[:12], head[:12]))
    changed, hunks, path, old = {}, {}, None, None
    rows, i = done.stdout.decode("utf-8", "replace").split("\n"), 0
    while i < len(rows):
        row = rows[i]
        i += 1
        if row.startswith("diff --git "):
            path = old = None
        elif row.startswith("--- "):
            name = row[4:].split("\t")[0]
            old = name[2:] if name.startswith("a/") else None
        elif row.startswith("+++ "):
            name = row[4:].split("\t")[0]
            path = name[2:] if name.startswith("b/") else old
            if path:
                changed.setdefault(path, set())
        else:
            hunk = HUNK.match(row)
            if not hunk or path is None:
                continue
            gone = 1 if hunk.group(1) is None else int(hunk.group(1))
            number = int(hunk.group(2))
            new = 1 if hunk.group(3) is None else int(hunk.group(3))
            if not new:
                changed[path].update(n for n in (number, number + 1) if n > 0)
            lines = []
            hunks.setdefault(path, []).append((number, new, lines))
            while (gone or new) and i < len(rows):
                body = rows[i]
                i += 1
                if body.startswith("-"):
                    gone -= 1
                    lines.append(body[1:].rstrip("\r"))
                elif body.startswith("+"):
                    new -= 1
                    changed[path].add(number)
                    number += 1
    return changed, hunks


def flat(text):
    """`text` with each run of whitespace made one space: a sentence rewrapped over other lines is the same sentence."""
    return " ".join(text.split())


def base_lines(text, hunks):
    """The base side of a file: its head `text` with each hunk's head lines put back to the lines it removed. It is
    read from the one diff, so it costs no git call. A hunk that adds no line removes after its head start line."""
    lines = text.splitlines()
    for start, count, gone in reversed(hunks):
        at = start if not count else start - 1
        lines[at:at + count] = gone
    return lines


def old_sentences(lines, rel):
    """The `flat` text of each sentence in `lines`, a file's base side, cut as head sentences are (`paragraph_rows`,
    `split_sentences`). A fence line is read as a blank line, so a base fence left open never makes the group unknown;
    the code in a fence then reads as sentences that no rule sentence matches."""
    text = "\n".join("" if FENCE.match(line) else line for line in lines)
    return {flat(s) for _, _, rows in paragraph_rows(text, rel, span_continues=True)
            for _, _, s in split_sentences(rows, rel)}


def home_anchors(text):
    """The rule anchors that the `Home:` lines of `text` name."""
    return [a for m in HOME_LINE.finditer(text) for a in RULE_REF.findall(m.group(1))]


def decision_records(root):
    """(the decisions folders, {slug: the rule anchors of its Home lines}) of the checkout at `root`. The folders are
    layout.candidates: where the repo keeps its records now, and where the layout puts them. A checkout with none of
    them holds no record. A folder that cannot be listed makes the group unknown."""
    try:
        wheres = layout.candidates(root, "decisions")
    except (layout.LayoutError, KeyError, OSError) as err:
        raise CannotRun("the decisions folder cannot be found: %s" % type(err).__name__)
    records = {}
    for where in wheres:
        folder = os.path.join(root, *where.split("/"))
        if not os.path.isdir(folder):
            continue
        try:
            names = sorted(n for n in os.listdir(folder) if n.endswith(".md"))
        except OSError as err:
            raise CannotRun("the decisions folder %s cannot be listed: %s" % (where, type(err).__name__))
        for name in names:
            text = read(folder, name)
            if text is None:
                raise CannotRun("cannot read record %s" % name[:-len(".md")])
            records[name[:-len(".md")]] = home_anchors(text)
    return wheres, records


def cited_records(unit, records):
    """The slugs of `records` that `unit` cites: a slug alone in a code span, or the rule anchor comment a record's Home
    line names. Comment openers inside a code span are code, as STRIPPED reads them."""
    by_anchor, cited = {}, set()
    for slug, anchors in records.items():
        for anchor in anchors:
            by_anchor.setdefault(anchor, []).append(slug)
    for found in STRIPPED.finditer(unit):
        if found.group("tick"):
            width = len(found.group("tick"))
            inner = found.group(0)[width:-width].strip()
            if inner in records:
                cited.add(inner)
        else:
            for anchor in rule_audit.claude_md_anchors(found.group(0)):
                cited.update(by_anchor.get(anchor, ()))
    return cited


def pr_body():
    """The pull request description: env PR_BODY when it is set, else `pull_request.body` of the JSON file that
    GITHUB_EVENT_PATH names, where a null body is empty. None when neither is there to read."""
    if "PR_BODY" in os.environ:
        return os.environ["PR_BODY"]
    path = os.environ.get("GITHUB_EVENT_PATH", "").strip()
    if not path:
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            pull = json.load(handle)["pull_request"]
        body = pull["body"] if "body" in pull else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return body if isinstance(body, str) else ("" if body is None else None)


def aligned_gaps(root, base, head):
    """(the gaps, the count of rule files read or None when the diff holds no file, the count of records changed) of base...head. A gap is (record slug, item
    line). It reads no PR body: probe_aligned clears gaps by the body, the lines mode names the lines that clear them."""
    changes, hunks = diff_changes(root, base, head)
    wheres, records = decision_records(root)
    if not changes:
        return [], None, 0
    changed = {os.path.basename(path)[:-len(".md")] for path in changes if path.endswith(".md") and os.path.dirname(path) in wheres}
    for slug in changed:
        # A record the PR deleted, or whose Home line it changed, is still cited by the anchor it held at base.
        gone = [line for where in wheres for _, _, lines in hunks.get(where + "/" + slug + ".md", []) for line in lines]
        old = records.setdefault(slug, [])
        old.extend(a for a in home_anchors("\n".join(gone)) if a not in old)
    units, files = child_unit_spans(root, rule_scope(root), walked(root), span_continues=True, sentences=True)
    hits, was = [], {}
    for rel, first, last, unit in units:
        # A diff line touches the sentence, and its text is not a sentence of the file's base side: a sibling edited on
        # its line, or the sentence moved with its text kept, leaves its text there.
        moved = not changes.get(rel, set()).isdisjoint(range(first, last + 1))
        if moved:
            if rel not in was:
                text = read(root, rel)
                if text is None:
                    raise CannotRun("cannot read %s" % rel)
                was[rel] = old_sentences(base_lines(text, hunks.get(rel, [])), rel)
            moved = flat(unit) not in was[rel]
        for slug in sorted(cited_records(unit, records)):
            if slug in changed and not moved:
                hits.append((slug, "  %s: %s:%d cites the record, the record changed and this sentence did not" % (slug, rel, first)))
            elif moved and slug not in changed:
                hits.append((slug, "  %s: %s:%d changed and cites the record, the record did not change" % (slug, rel, first)))
    return hits, files, len(changed)


def probe_aligned(root):
    base, head = os.environ.get("BASE_SHA", "").strip(), os.environ.get("HEAD_SHA", "").strip() or "HEAD"
    if not base:
        raise CannotRun("BASE_SHA, the base commit of the pull request, is not set")
    hits, files, changed = aligned_gaps(root, base, head)
    if files is None:
        return finish("aligned", [], "in shape - the pull request changes no file", 0)
    if hits:
        body = pr_body()
        if body is None:
            raise CannotRun("%d gap(s) found and the pull request body cannot be read here: set PR_BODY to it, "
                            "or run in a pull_request workflow, so a `Rules checked:` line can be read" % len(hits))
        checked = {m.group(1) for m in map(RULES_CHECKED.match, (l.strip() for l in body.splitlines())) if m}
        hits = [line for slug, line in hits if slug not in checked]
    if hits:
        hits.append("  fix: change the sentence or the record, or add one PR body line per record, "
                    "`Rules checked: <record> \u2014 no change`, then push a commit")
        return finish("aligned", hits, "out - %d line(s) to read in %d file(s)" % (len(hits) - 1, files), 1)
    return finish("aligned", hits, "in shape - %d rule file(s) read, %d record(s) changed" % (files, changed), 0)


def probe_lines(root, base):
    """Prints, one per line and once per record, the `Rules checked:` lines that probe_aligned would demand for base...HEAD,
    in record order. It prints nothing when none is owed. It reads no PR body, so a line a body already holds is printed
    again. The gaps come from aligned_gaps, the one reader the aligned group uses.

    An empty answer with exit 0 means that the commits owe no line and no rule file or decision record is uncommitted.
    A staged, unstaged or new (not ignored) rule file, or such a record or a deleted record, is named on one stderr line
    with exit 2: its lines are missing until it is committed. A deleted rule file owes no line, so it is not named, and
    neither is a tracked file equal to the base's copy, such as one a merge of the base brings in before its commit."""
    hits, _, _ = aligned_gaps(root, base, "HEAD")
    for slug in sorted({slug for slug, _ in hits}):
        print(RULES_CHECKED_LINE % slug)
    done = git_ok(root, "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all")
    if done is None or done.returncode != 0:
        raise CannotRun("git status cannot be read")
    wheres, in_scope, found = decision_records(root)[0], rule_scope(root), set(walked(root))

    def record(rel):
        return rel.endswith(".md") and os.path.dirname(rel) in wheres

    fields, dirty = iter(done.stdout.decode("utf-8", "replace").split("\0")), []
    for field in fields:
        if field:
            state, path = field[:2], field[3:]
            # A rename or copy carries its old path in the next field.
            old = next(fields, "") if "R" in state or "C" in state else ""
            if record(path) or record(old) or (path in found and in_scope(path)):
                dirty.append((state, path))
    if dirty:
        done = git_ok(root, "--no-optional-locks", "diff", "--name-only", "-z", "--no-renames", base, "--")
        if done is None or done.returncode != 0:
            raise CannotRun("git diff against the base cannot be read")
        differs = set(done.stdout.decode("utf-8", "replace").split("\0"))
        # git diff does not list an untracked file, so one is never taken as equal to the base's copy.
        dirty = [path for state, path in dirty if state == "??" or path in differs]
    if dirty:
        print("lines: not committed, so the lines for these changed files are missing: %s" % ", ".join(sorted(dirty)), file=sys.stderr)
        return 2
    return 0


FACTS_PR = re.compile(r"pr ([0-9]+) (open|merged)")
FACTS_REF = re.compile(r"ref ([A-Za-z0-9._/-]+) (present|absent)")
FACTS_REPO_FORM = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
FACTS_TIMEOUT = 20  # seconds per request: a hung API read must end as unknown, not stall the job
# A line that reads like a Facts line in any dress: a list, quote or heading mark, a numbered-list prefix, emphasis, the
# singular word, a full-width colon. `[^\S\n]` keeps the multi-line search below from running across a line end.
# Each mark is one character or one numbered-list prefix, so the match stays linear on a long run of marks.
FACTS_LABEL = re.compile(r"[^\S\n]*(?:(?:[-*_>#]|[0-9]+[.)])[^\S\n]*)*facts?(?:[*_`]|[^\S\n])*[:：]", re.I)
FACTS_LABEL_LINE = re.compile(r"^" + FACTS_LABEL.pattern, re.I | re.M)
FACTS_FORMS = "a claim reads `pr <N> open|merged` or `ref <name> present|absent`"
FACTS_VALUES = {"pr": ("open", "merged", "closed"), "ref": ("present", "absent")}


def facts_api(repo, token, path):
    """(HTTP status, parsed JSON body) of GET /repos/<repo>[/<path>]. A status other than 200 and 404, a transport error,
    a timeout or a body that is not JSON is CannotRun: an unread fact is never a pass."""
    request = urllib.request.Request(
        "https://api.github.com/repos/" + repo + ("/" + path if path else ""),
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                 "User-Agent": "compliance-probes-facts", "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(request, timeout=FACTS_TIMEOUT) as answer:
            status, body = answer.status, answer.read()
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise CannotRun("GitHub answered %d for %s" % (err.code, path))
        return 404, None
    except (OSError, ValueError, http.client.HTTPException) as err:
        # URLError and timeouts are OSError; a bad status line or a short body is HTTPException, which is neither.
        raise CannotRun("GitHub cannot be read for %s: %s" % (path, type(err).__name__))
    try:
        return status, json.loads(body.decode("utf-8"))
    except ValueError:
        raise CannotRun("GitHub sent no JSON for %s" % path)


def fact_value(kind, key):
    """The live value of one fact, the single source for the facts group. `kind` is `pr` (key: the number) or `ref`
    (key: a branch name). A pr is `open`, `merged` or `closed` (closed without a merge); a ref is `present` or `absent`.
    With env FACTS_FIXTURE it reads that JSON file's "<kind>:<key>" entry instead of GitHub, so a case never reaches the
    network. CannotRun when the value cannot be read."""
    fixture = os.environ.get("FACTS_FIXTURE", "").strip()
    if fixture:
        try:
            with open(fixture, encoding="utf-8") as handle:
                held = json.load(handle)
        except (OSError, ValueError) as err:
            raise CannotRun("the fact file cannot be read: %s" % type(err).__name__)
        value = held.get("%s:%s" % (kind, key)) if isinstance(held, dict) else None
        if value not in FACTS_VALUES[kind]:
            raise CannotRun("the fact file holds no value for %s %s" % (kind, key))
        return value
    token = os.environ.get("GITHUB_TOKEN", "").strip() or os.environ.get("GH_TOKEN", "").strip()
    repo = os.environ.get("FACTS_REPO", "").strip() or os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not token:
        raise CannotRun("no GITHUB_TOKEN or GH_TOKEN to read %s %s with" % (kind, key))
    if not FACTS_REPO_FORM.fullmatch(repo):
        raise CannotRun("FACTS_REPO or GITHUB_REPOSITORY does not name an owner/repo")
    if kind == "ref":
        status, body = facts_api(repo, token, "git/ref/heads/" + urllib.parse.quote(key, safe="/"))
        if status == 404:
            # The same 404 answers a repo the token cannot see, so absent is trusted only when the repo itself reads.
            if facts_api(repo, token, "")[0] != 200:
                raise CannotRun("repo %s cannot be read, so ref %s is not known absent" % (repo, key))
            return "absent"
        if not isinstance(body, dict) or "ref" not in body:
            raise CannotRun("GitHub sent no ref for %s" % key)
        return "present"
    status, body = facts_api(repo, token, "pulls/" + key)
    if status == 404 or not isinstance(body, dict) or body.get("state") not in ("open", "closed") \
            or not isinstance(body.get("merged"), bool):
        raise CannotRun("GitHub sent no usable state for pull request %s" % key)
    return "merged" if body["merged"] else body["state"]


def facts_claims(text, rel):
    """([(line number, claim text or None, why it is a gap or None)], the Facts lines read): one entry per claim of
    the record's one well-placed Facts line, plus one per Facts line that is misplaced or a second, one per line
    that reads like a Facts line but is not the exact `Facts:` form, one per line after a Facts line that is not
    blank, and one per empty claim. A line inside a code fence is never read."""
    lines = text.splitlines()
    outside = {n for _, _, rows in paragraph_rows(text, rel) for n, _ in rows}
    out, seen = [], 0
    for number, line in enumerate(lines, 1):
        if number not in outside or not FACTS_LABEL.match(line):
            continue
        if not line.startswith("Facts:"):
            out.append((number, line.strip(), "the label is not the exact `Facts:` at the start of the line"))
            continue
        # A claim cut off by a hard wrap would pass with its second line unread, so the Facts line ends its paragraph.
        if number < len(lines) and lines[number].strip():
            out.append((number + 1, lines[number].strip(), "the line after a Facts line must be blank or the end of the file"))
        seen += 1
        if seen > 1:
            out.append((number, line, "a record holds one Facts line"))
        elif number < 2 or not lines[number - 2].startswith("State:"):
            out.append((number, line, "the Facts line is not directly under a State line"))
        else:
            for claim in line[len("Facts:"):].split(";"):
                if claim.strip():
                    out.append((number, claim.strip(), None))
                else:
                    out.append((number, "empty claim", "a `;` at the start or end, or two `;` together, leave a claim empty"))
    return out, seen


def probe_facts(root):
    wheres, records = decision_records(root)
    gaps, checked, files, lives = [], 0, 0, {}
    for slug in sorted(records):
        for where in wheres:
            rel = "%s/%s.md" % (where, slug)
            text = read(root, rel)
            if text is None:
                continue
            claims, seen = facts_claims(text, rel) if FACTS_LABEL_LINE.search(text) else ([], 0)
            files += 1 if seen else 0
            for number, claim, why in claims:
                shown = "%s: %s:%d" % (claim, rel, number)
                if why is not None:
                    gaps.append("  %s %s" % (shown, why))
                    continue
                found = FACTS_PR.fullmatch(claim) or FACTS_REF.fullmatch(claim)
                if not found:
                    gaps.append("  %s %s" % (shown, FACTS_FORMS))
                    continue
                kind = "pr" if claim.startswith("pr ") else "ref"
                if (kind, found.group(1)) not in lives:
                    lives[kind, found.group(1)] = fact_value(kind, found.group(1))
                live = lives[kind, found.group(1)]
                checked += 1
                if live != found.group(2):
                    gaps.append("  %s %s" % (shown, live if live != "closed" else "closed (closed without a merge)"))
    if gaps:
        return finish("facts", gaps, "out - %d claim(s) to fix, %d record(s) with a Facts line" % (len(gaps), files), 1)
    return finish("facts", gaps, "in shape - %d claim(s) checked in %d record(s)" % (checked, files), 0)


# Actions whose whole work is bookkeeping. A job that runs only these, and no `run:` step, is light.
CI_LIGHT_USES = ("actions/checkout@", "actions/labeler@") + tuple(
    "%s/actions/%s@" % (SETTINGS_REPO, name) for name in ("ci-done-comment", "ci-alarm", "push-skip", "all-jobs-passed"))
# The one action whose outputs are read, at this ref only: a light step.
QUEUE_SCOPE_USES = SETTINGS_REPO + "/actions/queue-scope@stable"
# The shared action that runs the test files a pull request edits, at any ref.
TOUCHED_TESTS_ACTION = "actions/touched-tests"
# The lint and setup actions that are light on a draft only, and only where ci_runner_off_mac holds. In the queue, a lint
# that may skip stays unknown.
CI_DRAFT_LIGHT_USES = re.compile(r"actions/setup-(?:python|node)@.+|%s/actions/(?:code-check|zizmor|ste-lint"
                                 r"|claude-md-cites|silent-undo|readme-links|ruling-kind|stamp)@stable" % re.escape(SETTINGS_REPO))
# A cpu_heavy_hits hit that does not show a test or a build: a lint, an install, a clone, or a bare `make` whose target the
# hit does not name. A script with only such hits is not shown to be heavy or light.
CI_NOT_HEAVY = re.compile(
    r"(?:(?:npx|\S+ -m) )?(?:eslint|pylint|flake8|mypy|pyright|shellcheck|markdownlint|ruff|black)(?: .*)?"
    r"|(?:npm|pnpm|yarn|bun) (?:lint|check|verify|ci|install|i|add)(?:[:_-].*)?"
    r"|(?:pip|pip3|pipx|poetry|uv|brew|apt|apt-get|gem|bundle|composer|conda) \S+|\S+ -m pip"
    r"|cargo (?:check|clippy|install)|go (?:vet|install)|deno (?:lint|check|install)|pre-commit \S+|git clone|g?make")
# The actions that prove nothing about a change: a skip of one leaves no merge unproven.
CI_PROVES_NOTHING = re.compile(r"actions/(?:setup-[\w-]+|upload-artifact|download-artifact|cache(?:/save|/restore)?)@.+")
# A part of an `&&` or `||` chain that gives true or false, its quoted text emptied.
CI_TEST_PART = re.compile(r"==|!=|^[\s(]*(?:!|true\b|false\b|(?:always|success|failure|cancelled|contains)\()")
CI_EVENT_TYPES = ("opened", "synchronize", "reopened", "ready_for_review")
CI_OUTPUT_REF = re.compile(r"\b(?:needs|steps)\.[\w-]+\.outputs\.[\w-]+")
CI_OUTPUT_READ = re.compile(r"\b(?:needs\.[\w-]+\.(?:outputs\.|result\b)|steps\.[\w-]+\.outputs\.)")
# The whole of an `if:` this group evaluates. Anything else is unread, and never reaches eval.
CI_IF_FORM = re.compile(r"(?:\s|'[^']*'|github\.event_name\b|github\.event\.pull_request\.draft\b|github\.event\.action\b"
                        r"|needs\.[\w-]+\.result\b|needs\.scope\.outputs\.\w+|(?:always|success|failure|cancelled)\(\)"
                        r"|contains\b|True\b|False\b|==|!=|&&|\|\||!|\(|\)|,)*")
# What is fixed on a ready pull request: its ref is no branch, and it is not merged.
CI_PR_REF_TEST = re.compile(r"github\.ref\s*(==|!=)\s*'refs/heads/[^']*'")
CI_PR_MERGED_TEST = re.compile(r"github\.event\.pull_request\.merged\b(?:\s*(==|!=)\s*(true|false)\b)?")
CI_ENV_TEST = re.compile(r"(?<![\w.])env\.(\w+)")
# A step's `if:` line with a deeper line after it. uncommented() has already joined a folded `if: >`.
CI_STEP_IF_ON = re.compile(r"^((?:      - |        )if:[ \t]*)(\S.*)(?=\n(?:[ \t]*\n)* {9,}\S)", re.M)
CI_IF_GOES_ON = "?"  # no `if:` form starts so, so the step reads as one whose `if:` is not read
CI_BASE_REF = re.compile(r"github\.event\.pull_request\.base\.\w+|github\.base_ref\b|github\.event\.before\b"
                         r"|github\.event\.merge_group\.base_(?:sha|ref)\b")
CI_BASE_KEY = re.compile(r"^(?:(?:diff|merge)[_-])?base(?:[_-](?:sha|ref|branch|commit))?$", re.I)
CI_BASE_VAR = re.compile(r"\$(?:GITHUB_BASE_REF\b|\{GITHUB_BASE_REF\})")  # a `${GITHUB_BASE_REF:-x}` fallback is not one
CI_EXPR = re.compile(r"\$\{\{(.*?)\}\}")
# A branch-name test: true or false by the branch, so ci_eval tries it both ways, as it does an output.
CI_HEAD_REF_TEST = re.compile(r"startsWith\(\s*github\.head_ref\s*,\s*'[^']*'\s*\)")
# A step `if:` for one leg of a matrix, and the job's WORK value for a step narrowed by a scope output (skill ci-hygiene,
# platforms.md): an empty answer, or a scope job that did not succeed, still runs the step.
CI_MATRIX_IF = re.compile(r"(?:\$\{\{)?\s*matrix\.([\w-]+)\s*(==|!=)\s*('[^']*'|\d+)\s*(?:\}\})?")
CI_WORK = re.compile(r"\$\{\{\s*needs\.([\w-]+)\.result\s*!=\s*'success'\s*\|\|\s*needs\.\1\.outputs\.[\w-]+\s*!=\s*'false'\s*\}\}")
CI_MAX_OUTPUTS = 5  # time-pinned-ok: a count of outputs one `if:` reads, no time
# The only commands that leave a detect step light, each matched as the exact word, so `./test` is not `test`.
CI_LIGHT_COMMANDS = frozenset(("git", "echo", "printf", "test", "[", "grep", "sed", "awk", "jq", "cut", "cat",
                               "set", "true", "read"))
# What can carry a value past the guard: a write (a `>` not to /dev/null or a descriptor, git's `--output`, the step's
# output or env file, a `::set-` command), `read`, or a `${NAME:=}`. `tee` and `mapfile` are not light commands.
CI_PASSES_ON = re.compile(r""">(?!>?[ \t]*(?:["']?/dev/null["']?|&[ \t]*(?:\d+|-))(?![^\s;&|)]))"""
                          r"|--output\b|GITHUB_(?:OUTPUT|ENV)\b|::set-(?:output|env)\b|\bread\b|\$\{\w+(?:\[[^]]*\])?:?=")
CI_GIT_READS = frozenset(("diff", "log", "show", "rev-parse", "rev-list", "merge-base", "ls-files", "ls-tree",
                          "cat-file", "diff-tree", "status", "name-rev", "describe"))  # git commands that only read and print
CI_SHELL_WORDS = LOOP_KEYWORDS | {"fi", "done", "!", "}", ")"}  # words that stand before a command and run nothing
CI_SUMMARY_WRITE = re.compile(r""">>?[ \t]*["']?\$\{?GITHUB_STEP_SUMMARY\}?["']?""")  # a write no step reads
# A whole line that writes a fixed text as one output or env value: group 1 is the name.
CI_LITERAL_WRITE = re.compile(r"""[ \t]*echo "([\w-]+)=[^"$`\\]*" >> "?\$\{?GITHUB_(?:OUTPUT|ENV)\}?"?[ \t]*""")
CI_FD_AMP = re.compile(r"(?<=[<>])&(?=[\d-])|&(?=>)")  # the `&` of `2>&1` and `&>`, which backgrounds nothing


def ci_facts(inner, event, actions, unlabeled):
    """`inner`, an `if:` expression, with what is known of an unlabeled run, and of a ready pull request, put in."""
    if not unlabeled:
        return inner
    inner = ADDED_LABEL_TEST.sub("False", LABEL_TEST.sub("False", inner))
    if event == "pull_request" and set(actions or ()) <= set(CI_EVENT_TYPES):
        inner = CI_PR_REF_TEST.sub(lambda m: str(m.group(1) == "!="), inner)
        inner = CI_PR_MERGED_TEST.sub(lambda m: str(bool(m.group(1)) and (m.group(1) == "==") == (m.group(2) == "false")), inner)
    return inner


def ci_literals(inner):
    """`inner` with each `true` and `false` outside quotes as Python writes it."""
    return re.sub(r"'[^']*'|\b(true|false)\b", lambda m: m.group(1).title() if m.group(1) else m.group(0), inner)


def ci_unread(expr, event, actions=None, unlabeled=False):
    """True when `expr` has a form that is not read, whatever values the outputs it names take."""
    from all_jobs_passed_rules import unwrap
    inner = ci_facts(unwrap(expr) or "", event, actions, unlabeled)
    return not inner or not CI_IF_FORM.fullmatch(ci_literals(CI_OUTPUT_REF.sub("needs.scope.outputs.o", inner)))


def ci_eval(expr, event, draft=False, results=None, known=None, actions=None, unlabeled=False):
    """True or False when every possible value of the outputs `expr` reads gives that answer. None when they disagree or
    `expr` cannot be read. `known(ref, queued)` gives the value of an output on a base with or without a merge queue,
    or None for one to guess. `actions`: the `github.event.action` values
    tried, one true one being enough; by default each that starts a run of `event`. `unlabeled`: the run carries no
    label, so every named-label test reads false."""
    from all_jobs_passed_rules import eval_value, unwrap  # lazy: it loads the rules of checks.yml
    inner = unwrap(expr)
    if not inner:
        return None
    inner = ci_facts(inner, event, actions, unlabeled)
    refs = list(dict.fromkeys(CI_OUTPUT_REF.findall(inner)))
    # Both queue states, each with its own values: the outputs of one run stay together.
    head_tests = list(dict.fromkeys(CI_HEAD_REF_TEST.findall(inner)))
    fixed = [[known(ref, queued) if known else None for ref in refs] + [None] * len(head_tests) for queued in (False, True)]
    if any(row.count(None) > CI_MAX_OUTPUTS for row in fixed):
        return None
    for number, ref in enumerate(refs):
        inner = re.sub(re.escape(ref) + r"(?![\w-])", "needs.scope.outputs.o%d" % number, inner)
    for number, test in enumerate(head_tests, len(refs)):
        inner = inner.replace(test, "(needs.scope.outputs.o%d == 'true')" % number)
    values = list(dict.fromkeys(["true", "false", ""] + re.findall(r"'([^']*)'", inner)))
    inner = ci_literals(inner)
    if not CI_IF_FORM.fullmatch(inner):
        return None
    actions = actions or (("checks_requested",) if event == "merge_group" else ("opened", "synchronize", "reopened"))
    answers = set()
    try:
        for picked in itertools.chain.from_iterable(
                itertools.product(*(values if value is None else [value] for value in row)) for row in fixed):
            outs = {"o%d" % number: value for number, value in enumerate(picked)}
            answers.add(any(eval_value(inner, event, "false", draft=draft, results=results, needs=tuple(results or ()),
                                       values=outs, action=action) for action in actions))
            if len(answers) > 1:
                return None
    except Exception:  # an `if:` eval_value cannot read is unknown, never a skip
        return None
    return answers.pop()


def ci_script(step):
    """The step's `run:` script, "" when it has none. A quoted one-line script is read without its quotes."""
    from all_jobs_passed_rules import step_key, yaml_scalar
    from workflow_steps import run_body
    body = run_body(step) or ""
    return yaml_scalar(body) if body == step_key(step, "run") else body


def ci_heavy_hits(step):
    """The CPU brake's heavy hits of the step's `run:` script."""
    return cpu_heavy_hits(split_segments(strip_heredoc_bodies(ci_script(step))))


def ci_whole_script(step):
    """The step's script when all of it is read as a POSIX shell script, else None."""
    from all_jobs_passed_rules import step_key
    header = step_key(step, "run")
    if header is None or step_key(step, "shell") not in (None, "bash", "sh"):
        return None
    if not re.fullmatch(r"\|[+-]?", header):
        quote = header[:1] if header[:1] in ("'", '"') else ""
        if quote:  # yaml_scalar stops at the first closing quote and decodes no escape
            if header[-1:] != quote or quote in header[1:-1] or (quote == '"' and "\\" in header):
                return None
        elif header[:1] in ("|", ">", "&", "*", "!"):  # a folded script, a header not read, an anchor, alias or tag
            return None
        after = re.split(r"^(?:      - |        )run:.*$", step, maxsplit=1, flags=re.M)[1]
        deeper = next((line for line in after.split("\n") if line.strip()), "")
        if deeper.startswith(" " * 9):  # the value goes on past its line
            return None
    return ci_script(step).strip() or None


def ci_light(step, child_scripts=True):
    """True when the step's script can be read in full and ci_light_text reads it as light."""
    script = ci_whole_script(step)
    return script is not None and ci_light_text(script, child_scripts)


def ci_light_step(step, child_scripts=True, skipped=False):
    """True when `step` is shown to be light: a script that ci_light reads as light with no heavy hit, or a bookkeeping
    or QUEUE_SCOPE_USES action. With `skipped`, the question is whether skipping the step can skip a test, so a
    CI_PROVES_NOTHING action is light too."""
    from all_jobs_passed_rules import step_key, yaml_scalar
    if step_key(step, "run") is not None:
        return not ci_heavy_hits(step) and ci_light(step, child_scripts)
    uses = yaml_scalar(step_key(step, "uses") or "")
    if skipped and CI_PROVES_NOTHING.fullmatch(uses):
        return True
    return uses.startswith(CI_LIGHT_USES) or uses == QUEUE_SCOPE_USES


def ci_label(step):
    """What a line calls the step: its name, else the start of its script, else its action."""
    from all_jobs_passed_rules import step_key, yaml_scalar
    name = yaml_scalar(step_key(step, "name") or "")
    if name:
        return name
    if step_key(step, "run") is not None:
        return ci_script(step).strip().split("\n")[0][:60]
    return yaml_scalar(step_key(step, "uses") or "")


def ci_is_test(inner):
    """True when the expression `inner` gives true or false: each part of its `&&` and `||` chain is a comparison, a
    negation or a function that answers so. Any other part hands its own text on."""
    bare = re.sub(r"'[^']*'", "''", inner)
    return all(CI_TEST_PART.search(part) for part in re.split(r"&&|\|\|", bare))


def ci_written_variable(script, name):
    """The variable VAR when the script writes the output `name` once, on a line `echo "name=${VAR}" >>
    "$GITHUB_OUTPUT"` that only plain commands stand before, and never assigns VAR. Each later line either writes a
    fixed text under another name or only tests and prints (ci_inert), so none can write `name` again. Else None."""
    if script is None or len(re.findall(r"(?<![\w-])%s(?:=|<<)" % re.escape(name), script)) != 1:
        return None
    write = re.compile(r'echo "%s=\$\{?(\w+)\}?" >> "?\$\{?GITHUB_OUTPUT\}?"?' % re.escape(name))
    lines = [line.rstrip() for line in script.split("\n")]
    for at, line in enumerate(lines):
        found = write.fullmatch(line)
        if found:
            var = found.group(1)
            rest = "\n".join(lines[:at] + lines[at + 1:])
            later = [after for after in lines[at + 1:]
                     if (fixed := CI_LITERAL_WRITE.fullmatch(after)) is None or fixed.group(1) == name]
            if not ci_inert("\n".join(later)):
                return None
            return None if re.search(r"(?<![\w$])%s:?\+?=|\{%s:?=" % (var, var), rest) else var
        lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        try:
            words = list(lexer)
        except ValueError:  # an open quote or a line that goes on
            return None
        if words and (words[0] not in ("echo", "printf", "set", ":") or "-v" in words
                      or any(word and set(word) <= set(";&|()<>") and word not in (">", ">>") for word in words)):
            return None
    return None


def ci_unjudged(text):
    """`text` without `if:` lines and the `strategy:` and `outputs:` maps. What is left, such as a script, a `with:`
    input or an `env:` value, takes a value as it is (CiWorkflow.unjudged drops the `env:` values it judges)."""
    kept, depth = [], None
    for line in text.split("\n"):
        if depth is not None and (not line.strip() or len(line) - len(line.lstrip()) > depth):
            continue
        depth = None
        opens = re.fullmatch(r"( *(?:- )?)(?:strategy|outputs):[ \t]*", line)
        if opens:
            depth = len(opens.group(1))
        elif not re.match(r" *(?:- )?if:", line):
            kept.append(line)
    return "\n".join(kept)


def ci_dropped(step, room):
    """The words for the first step of a job that may not run on merge_group: the step, its `if:`, and the edit that
    clears it where one is known, in at most `room` characters."""
    from all_jobs_passed_rules import step_key, unwrap
    expr = step_key(step, "if") or ""
    inner = unwrap(expr) or ""
    scope = re.search(r"\bneeds\.([\w-]+)\.outputs\.", inner)
    step_ref = re.search(r"\bsteps\.([\w-]+)\.outputs\.", inner)
    edit = ""
    if scope:
        edit = "; let job %s use the queue-scope action, or a base set on merge_group" % scope.group(1)
    elif step_ref:
        edit = "; write this step's `if:` as `github.event_name == 'merge_group' || (...)`"
    head, mid = "step %s may not run on merge_group" % ci_label(step)[:40], " (if: %s)"
    left = max(room - len(head) - len(mid % "") - len(edit), 20)
    return (head + mid % (expr if len(expr) <= left else expr[:left - 3] + "...") + edit)[:room]


def names_macos(runs_on):
    """True when a `runs-on:` value shows a Mac: a MACOS_LABEL image, or `macos` in it."""
    return "macos" in runs_on or re.search(MACOS_LABEL, runs_on) is not None


def ci_runner_off_mac(block):
    """True when the job's `runs-on:` cannot be a Mac: a one-line literal, a scalar or a flow list, with no expression,
    no `macos` in any letter case and no names_macos label. A block list, a map, a block scalar, an alias or a value over
    several lines shows nothing."""
    from all_jobs_passed_rules import job_key
    value = job_key(block, "runs-on") or ""
    if not re.fullmatch(r"\[[^\[\]]*\]|[^\[{|>&*!].*", value) or "${{" in value or "*" in value or "macos" in value.lower() or names_macos(value):
        return False
    return not re.search(r"^    runs-on:.*\n(?:[ \t]*(?:#.*)?\n)*     [ \t]*[^ \t\n#]", block, re.M)


def ci_light_text(script, child_scripts=True, git_reads=False):
    """True when each command of `script` is known light: a CI_LIGHT_COMMANDS word, or, with `child_scripts`, `bash` or
    `python3` with a script under .github/scripts/, which is not read. With `git_reads`, a `git` command is light only when
    its subcommand, after any `-C dir` or `--no-pager`, is in CI_GIT_READS."""
    texts, too_deep = _substitutions(strip_heredoc_bodies(script), arithmetic=False)
    for text, _ in texts:
        for segment in split_segments(text):
            for part in _ampersand_split(CI_FD_AMP.sub("", segment)):
                words = segment_tokens(strip_redirections(part))
                if words is None:
                    return False
                while words and (words[0] in CI_SHELL_WORDS or ASSIGNMENT.match(words[0])):
                    words = words[1:]
                if not words or words[0] == "for":  # a `for` header runs nothing; its body is in later segments
                    continue
                command = GLUED_OPEN.sub("", words[0])
                if command == "git" and git_reads:
                    rest = words[1:]
                    while rest[:1] in (["-C"], ["--no-pager"]):
                        rest = rest[2 if rest[0] == "-C" else 1:]
                    if not rest or rest[0] not in CI_GIT_READS:
                        return False
                if command in CI_LIGHT_COMMANDS:
                    continue
                path = words[1] if child_scripts and command in ("bash", "python3") and len(words) > 1 else ""
                if "$" in path or not posixpath.normpath(path).startswith(".github/scripts/"):
                    return False
    return not too_deep


def ci_inert(script):
    """True when `script` only tests and prints: known light commands that pass no value on, but to the step summary."""
    text = "\n".join(line for line in script.split("\n") if not line.lstrip().startswith("#"))
    return ci_light_text(text, child_scripts=False) and not CI_PASSES_ON.search(CI_SUMMARY_WRITE.sub("", text))


def ci_uses_in(text, var):
    """True when the shell `text` expands `$var`: outside single quotes, and not after a backslash."""
    quote, at = "", 0
    expands = re.compile(r"\$\{?[!#]?%s(?!\w)" % re.escape(var))
    while at < len(text):
        char = text[at]
        if char == "\\" and quote != "'":
            at += 2
            continue
        if char in "\"'" and quote in ("", char):
            quote = "" if quote else char
        elif char == "$" and quote != "'" and expands.match(text, at):
            return True
        at += 1
    return False


def ci_guard_test(command, var, events):
    """True when `command` is a test that fails on a merge_group run, where `var` is empty: `-n "$var"`, or an event
    variable of `events` equal to another event's name. An unquoted `[ -n $var ]` holds when `var` is empty."""
    def expands(name):
        return r"\$(?:%s|\{%s\})" % (re.escape(name), re.escape(name))

    value = expands(var)
    forms = [r'\[ +-n +"%s" +\]' % value, r'test +-n +"%s"' % value, r'\[\[ +-n +"?%s"? +\]\]' % value]
    other = r"""(["']?)(?!merge_group\b)[a-z_]+\1"""
    for event in events:
        name = expands(event)
        forms += [r'\[ +"%s" +==? +%s +\]' % (name, other), r'test +"%s" +==? +%s' % (name, other),
                  r'\[\[ +"?%s"? +==? +%s +\]\]' % (name, other)]
    return any(re.fullmatch(form, command) for form in forms)


def ci_guarded(script, var, events):
    """True when `script` expands `$var` only where a merge_group run never gets: in the `then` of an `if` on a
    ci_guard_test, or later in its `&&` list. A name set from `var` counts as `var`. False when a command other than
    such a test is not light (a child's script too: it may read `var` from the environment; a `git` command that does more
    than read and print too: it may keep the base for a later step), or when the script has a
    CI_PASSES_ON hit, a here-document, `printf -v`, `!` or a lone `&`, or sets `var` or an event variable."""
    names = "|".join(re.escape(name) for name in (var, *events))
    sets = (r"(?<![\w$])(?:%s)\+?=|\$\{(?:%s):?=|\b(?:read|for|unset)\b[^;\n]*(?<![\w$])(?:%s)\b"
            r"""|\bprintf[\s\\]+["']?-v""" % (names, names, names))
    if "<<" in script or re.search(sets, script):
        return False
    ends = []
    segments = split_segments(script, ends)
    # of each open `if`: [True in its `then`, its condition guards, its condition holds a `||`]
    frames = []
    made = set()  # names set from `var`: empty on merge_group too
    guard, either, uses = False, False, False  # of the current `&&` list: a test guards it, it holds a `||`
    for segment, end in zip(segments, ends):
        command = segment.strip()
        if len([part for part in _ampersand_split(CI_FD_AMP.sub("", command)) if part.strip()]) > 1:
            return False  # a lone `&` starts a command that no test before it covers
        while True:
            word = re.match(r"(if|then|elif|else|fi|do|while|until|done|!|\{|\})(?:\s+|$)", command)
            if not word:
                break
            word, command = word.group(1), command[word.end():]
            if word == "if":
                frames.append([False, False, False])
                guard = either = False
            elif word == "!":
                return False  # a negated test or group turns the guard round
            elif word in ("then", "elif", "else", "fi"):
                if not frames:
                    return False
                guard = either = False
                if word == "fi":
                    frames.pop()
                elif word == "then":
                    frames[-1][0] = True
                else:
                    frames[-1] = [False, False, False]
        if not command:
            continue  # the line break after `&&` keeps the list
        guarded = guard or any(frame[0] and frame[1] and not frame[2] for frame in frames)
        test = ci_guard_test(command, var, events)
        # The test of the event names no `var`, and the test of `var` may expand it anywhere.
        if not test:
            used = ci_uses_in(command, var)
            uses = uses or used
            used = used or any(ci_uses_in(command, name) for name in made)
            if (used and not guarded) or not ci_light_text(command, child_scripts=False, git_reads=True):
                return False
            if used:
                made.update(re.findall(r"(?<![\w$-])([A-Za-z_]\w*)\+?=", command))
                made.update(re.findall(r"^for\s+(\w+)", command))
        guard = guard or (test and not either and end != "|")  # a piped test stops nothing
        either = either or end == "||"
        if frames and not frames[-1][0]:
            frames[-1][1], frames[-1][2] = guard, frames[-1][2] or either
        if end not in ("&&", "|", "||"):
            guard = either = False
        elif end == "||":
            guard = False
    return uses and not CI_PASSES_ON.search(script)  # a later command or step would read it empty


@functools.lru_cache(maxsize=None)
def queue_scope_outputs(actions_dir, event, draft, queued):
    """{output name: value} of the queue-scope action on one run, from running its own queue-scope.sh in `stage` mode, or
    None when that cannot be done. The script reads only the base's rules, through `gh`: a shell function answers in its
    place, so no token, network or child file is used. Only a pull_request draft or a merge_group run is asked: a ready
    pull request can reach the script's read of an earlier run."""
    folder = os.path.join(actions_dir, "queue-scope")
    declared = ci_block(read(folder, "action.yml") or "", "outputs")
    bash = find_git_bash()
    if declared is None or bash is None or not (event == "merge_group" or (event == "pull_request" and draft)):
        return None
    queued = queued and event == "pull_request"  # no other run reads the rules
    answer = """printf '%s' '[{"type":"merge_queue"}]'""" if queued else "return 1"
    env = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT") if name in os.environ}
    env.update(EVENT=event, DRAFT="true" if draft else "false", REPO="owner/repo", BASE_REF="main",
               PY=sys.executable.replace("\\", "/"))
    try:
        code, out, hung = _nowindow.run_until_hang(
            [bash, "--noprofile", "--norc", "-c", 'gh() { %s; }; python3() { "$PY" "$@"; }; . "$0" stage' % answer,
             os.path.join(folder, "queue-scope.sh").replace("\\", "/")],
            cwd=folder, env=env, stdin=subprocess.DEVNULL)
    except OSError:
        return None
    printed = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    if code != 0 or hung or printed.get("queued") != ("true" if queued else "false"):
        return None
    name, outputs = None, {}
    for line in declared[1]:
        entry = re.fullmatch(r"  ([\w-]+):\s*", line)
        value = re.fullmatch(r"    value:\s*\$\{\{ *steps\.read\.outputs\.([\w-]+) *\}\}\s*", line)
        if entry:
            name = entry.group(1)
        elif value and name and value.group(1) in printed:
            outputs[name] = printed[value.group(1)]
    return outputs


def ci_script_lines(step):
    """The lines of the step's `run:` script that a hand reading may quote: each stripped, no blank or comment line."""
    return [line for line in map(str.strip, ci_script(step).split("\n")) if line and not line.startswith("#")]


def ci_install(words):
    """True for a command that only installs packages: `npm ci` or `npm install`, `pip install`, `apt-get install`."""
    if words[:1] == ["sudo"]:
        words = words[1:]
    if words[:1] == ["npm"]:
        args = [word for word in words[1:] if word not in ("-s", "--silent")]
        if args[:1] == ["--prefix"]:
            args = args[2:]
        return args[:1] in (["ci"], ["install"])
    if words[:1] in (["python"], ["python3"]) and words[1:2] == ["-m"]:
        words = words[2:]
    return words[:2] in (["pip", "install"], ["pip3", "install"], ["apt-get", "install"])


def ci_heavy(step):
    """True when the step's `run:` script is shown to test or build."""
    return any(not CI_NOT_HEAVY.fullmatch(hit) for hit in ci_heavy_hits(step))


# The commands that start no test, no build and no browser: linters, and the shell words around them. A `run:` step on
# a draft passes only when each command it resolves to is one of these.
CI_LIGHT_LINTERS = frozenset(("actionlint", "black", "eslint", "flake8", "markdownlint", "mypy", "prettier", "pylint",
                              "pyright", "ruff", "shellcheck", "stylelint", "yamllint"))
CI_LIGHT_SHELL = frozenset(("echo", "printf", "true", "test", "[", "exit", "set", ":"))
# Makefile text that changes what a target runs, or runs a command of its own, and is not followed.
CI_UNREAD_MAKE = re.compile(r"^[ \t]*[-s]?include\b|^[ \t]*(?:define|ifn?eq|ifn?def)\b|\$[({](?:shell|eval)\b|^[\w.-]+[ \t]*!="
                            r"|^\.(?:DEFAULT|RECIPEPREFIX)\b|^(?:(?:export|override)[ \t]+)*(?:SHELL|\.SHELLFLAGS|MAKEFLAGS)"
                            r"[ \t]*[:+?]*=", re.M)


def ci_hit_heavy(command):
    """True when the CPU brake's read shows that `command` tests or builds."""
    return any(not CI_NOT_HEAVY.fullmatch(hit) for hit in cpu_heavy_hits([command]))


def ci_folder(folder, step):
    """`step` from `folder`, both relative to the child's root, "" for the root. None when it leaves the root."""
    path = posixpath.normpath(posixpath.join(folder, step))
    if path.startswith(("/", "..")) or "$" in path:
        return None
    return "" if path == "." else path


def ci_worst(weights):
    """One weight of many: "heavy" when one is, else None (not read) when one is or there is none, else "light"."""
    if "heavy" in weights:
        return "heavy"
    return "light" if weights and None not in weights else None


def ci_run_weight(script, root, files, folder="", seen=()):
    """"light", "heavy" or None (not read) for the shell `script` run in `folder`. A `make` target is read from the
    tracked Makefile and an `npm run` script from the tracked package.json, down to the commands they start."""
    texts, too_deep = _substitutions(strip_heredoc_bodies("\n".join(uncommented(script))), arithmetic=False)
    weights = [None] if too_deep or "${{" in script else []
    for text, _ in texts:
        for segment in split_segments(text):
            for part in _ampersand_split(CI_FD_AMP.sub("", segment)):
                words = segment_tokens(strip_redirections(part))
                if words is None:
                    weights.append(None)
                    continue
                while words and (words[0] in CI_SHELL_WORDS or ASSIGNMENT.match(words[0])):
                    words = words[1:]
                if not words:
                    continue
                command = GLUED_OPEN.sub("", words[0])
                if command == "make":
                    weights.append(ci_make_weight(words[1:], root, files, folder, seen))
                elif ci_hit_heavy(part):
                    weights.append("heavy")
                elif ci_install(words):
                    weights.append("light")
                elif command == "npm":
                    weights.append(ci_npm_weight(words[1:], root, files, folder, seen))
                else:
                    weights.append("light" if command in CI_LIGHT_LINTERS | CI_LIGHT_SHELL else None)
    return ci_worst(weights)


def ci_npm_weight(words, root, files, folder, seen):
    """The weight of `npm <words>`: of the `run` script it names and its `pre` and `post` scripts, else None."""
    args = [word for word in words if word not in ("-s", "--silent")]
    if "--prefix" in args[:-1]:
        at = args.index("--prefix")
        folder = ci_folder(folder or ".", args[at + 1])
        del args[at:at + 2]
    if folder is None or len(args) != 2 or args[0] not in ("run", "run-script"):
        return None
    rel, name = posixpath.join(folder, "package.json"), args[1]
    if rel not in files or (rel, name) in seen:
        return None
    try:
        scripts = json.loads((read(root, rel) or "").lstrip("\ufeff"))["scripts"]
        found = [scripts[key] for key in ("pre" + name, name, "post" + name) if key == name or key in scripts]
    except (ValueError, KeyError, TypeError):
        return None
    if not all(isinstance(script, str) for script in found):
        return None
    return ci_worst([ci_run_weight(script, root, files, folder, seen + ((rel, name),)) for script in found])


def ci_make_weight(words, root, files, folder, seen):
    """The weight of `make <words>`: of the recipe of each target and of its prerequisites. None for another option, a
    variable on the command line, no named target, or a Makefile with CI_UNREAD_MAKE text."""
    args, targets = list(words), []
    while args:
        word = args.pop(0)
        if word == "-C" and args:
            folder = ci_folder(folder or ".", args.pop(0))
        elif word in ("-s", "--silent", "--no-print-directory"):
            continue
        elif word.startswith("-") or "=" in word:
            return None
        else:
            targets.append(word)
    if folder is None or not targets:
        return None
    rel = next((path for name in ("GNUmakefile", "makefile", "Makefile")
                for path in [posixpath.join(folder, name)] if path in files), None)
    text = read(root, rel) if rel else None
    if text is None:
        return None
    text = text.replace("$(MAKE)", "make").replace("${MAKE}", "make")
    weights = [None] if CI_UNREAD_MAKE.search("\n".join(uncommented(text))) else []
    expanded = MAKE_CONTINUATION.sub(" ", expand_make_vars(text))
    recipes, (needs, slashed_rules) = make_recipes(expanded), make_prerequisites(expanded)
    done, queue = set(), [(name, True) for name in targets]
    while queue:
        name, goal = queue.pop()
        if name in done:
            continue
        done.add(name)
        if name in slashed_rules:
            weights.append(None)
        if name not in recipes:
            if goal or posixpath.join(folder, name) not in files:  # a tracked file needs no rule
                weights.append(None)
            continue
        queue += [(word, False) for word in needs.get(name, [])]
        script = "\n".join(line.strip().lstrip(MAKE_RECIPE_PREFIXES + " ") for line in recipes[name].split("\n"))
        if not script.strip():
            weights += [] if needs.get(name) else [None]
        elif (rel, name) in seen:
            weights.append(None)
        else:
            weights.append(ci_run_weight(script.replace("$$", "$"), root, files, folder, seen + ((rel, name),)))
    return ci_worst(weights)


def ready_step_names(root, files, text, block, job):
    """The step names of `job` that the merge tool reads from the draft run: the tracked `merge.readyChecks`, grouped by
    its ready_job_groups, without its DRAFT_READY_NOT_READ rows. It reads only the workflow named Host.READY_FLOW, and
    no matrix job, whose check rows carry other names. `text` is the workflow and `block` the job. A list that cannot be
    read names none, so no step is excused."""
    if ".github/stamp.json" not in files:
        return set()
    try:
        checks = json.loads((read(root, ".github/stamp.json") or "").lstrip("\ufeff"))["merge"]["readyChecks"]
    except (ValueError, KeyError, TypeError):
        return set()
    if not isinstance(checks, list) or not all(isinstance(name, str) for name in checks):
        return set()
    folder = os.path.join(os.path.dirname(HERE), "merge")
    if folder not in sys.path:
        sys.path.append(folder)
    import merge  # the one home of what a draft run is read for; loaded only for a child with a list
    from all_jobs_passed_rules import yaml_scalar
    flow = re.search(r"^name:[ \t]*(.*?)[ \t]*$", text, re.M)
    matrix = re.search(r"""^ {5,}["']?matrix["']?[ \t]*:|^    strategy:.*\bmatrix\b""", block, re.M)
    if matrix or not flow or yaml_scalar(flow.group(1)) != merge.Host.READY_FLOW:
        return set()
    asked = [row for row in checks if merge._rp.bare_row(row) not in merge._rp.DRAFT_READY_NOT_READ]
    return {step for _, step in merge.ready_job_groups(asked).get(job, [])}


class CiWorkflow:
    """One uncommented workflow and the run state of its jobs."""

    def __init__(self, text, actions=None, unlabeled=False):
        self.text = text
        self.actions = actions  # ci_eval's `actions`
        self.unlabeled = unlabeled  # ci_eval's `unlabeled`, for every `if:` read here
        self.states = {}
        self.judged = {}  # outputs_judged's answers
        self.outputs = {}  # step_output's answers
        self.reading = set()  # the step outputs being read, so a cycle of `if:`s ends
        self.narrowings = set()  # `J.O` of each scope output that queue_bases read a step as narrowed by

    def block(self, job):
        from all_jobs_passed_rules import job_block
        return job_block(self.text, job)

    def needs(self, job):
        from all_jobs_passed_rules import needs_of
        return needs_of(self.block(job)) or []

    def ancestors(self, job):
        seen, queue = [], list(self.needs(job))
        while queue:
            name = queue.pop(0)
            if name not in seen and self.block(name) is not None:
                seen.append(name)
                queue += self.needs(name)
        return seen

    def condition(self, job):
        """The job-level `if:` without its quotes, "" when there is none, or None when it goes on past its line."""
        from all_jobs_passed_rules import yaml_scalar
        block = self.block(job)
        found = re.search(r"^    if:[ \t]*(.*?)[ \t]*$", block, re.M)
        if not found:
            return ""
        after = next((line for line in block[found.end():].split("\n")[1:] if line.strip()), "")
        return None if after.startswith("     ") else yaml_scalar(self.unfolded(found.group(1))) or None

    def unfolded(self, expr):
        """An `if:` without the mark of a folded block, on the unlabeled reads."""
        return CI_FOLD_MARK.sub("", expr) if self.unlabeled else expr

    def step_if(self, job, step, event, draft):
        """The step's `if:`, or None. On the unlabeled reads each `env.NAME` that the file sets and that can be read
        stands as its value: the text, `'true'` or `'false'` for a fixed test, else an output of a step that is guessed."""
        from all_jobs_passed_rules import step_key
        expr = step_key(step, "if")
        if expr is None or not self.unlabeled:
            return expr
        env = {**env_values(self.text, 0), **env_values(self.block(job), 4), **env_values(step, 8)}

        def value(found):
            text = env.get(found.group(1))
            whole = CI_EXPR.fullmatch(text or "")
            if not whole:
                return found.group(0) if text is None or "${{" in text or "'" in text else "'%s'" % text
            inner = whole.group(1).strip()
            if ci_unread(inner, event, self.actions, self.unlabeled):
                return found.group(0)
            answer = None
            if ci_is_test(inner):
                answer = ci_eval(inner, event, draft, dict.fromkeys(self.ancestors(job), "success"),
                                 self.known(job, event, draft), self.actions, self.unlabeled)
            if answer is not None:
                return "'%s'" % str(answer).lower()
            return "steps.env-%s.outputs.value" % found.group(1) if CI_OUTPUT_READ.search(inner) else found.group(0)

        return CI_ENV_TEST.sub(value, self.unfolded(expr))

    def step_unread(self, job, step, event, draft):
        expr = self.step_if(job, step, event, draft)
        return expr is not None and ci_unread(expr, event, self.actions, self.unlabeled)

    def job_unread(self, job, event, draft):
        """True when it cannot be told that `job` starts because an `if:` of it, or of a job it needs, is not read. An
        `if:` that only depends on an output is read."""
        from test_windows_split import condition_of
        if self.runs(job, event, draft) is not None:
            return False
        for name in [job, *self.ancestors(job)]:
            if self.runs(name, event, draft) is None:
                expr = self.condition(name)
                if expr is None or any(self.block(need) is None for need in self.needs(name)) \
                        or expr and ci_unread(condition_of(expr), event, self.actions, self.unlabeled):
                    return True
        return False

    def runs(self, job, event, draft):
        """True, False or None (cannot tell): does `job` start on a run of `event`?"""
        key = (job, event, draft)
        if key not in self.states:
            self.states[key] = None  # a cycle reads as unknown
            self.states[key] = self._runs(job, event, draft)
        return self.states[key]

    def _runs(self, job, event, draft):
        from test_windows_split import condition_of
        if self.block(job) is None or any(self.block(name) is None for name in self.needs(job)):
            return None
        expr = self.condition(job)
        if expr is None:
            return None
        ancestors = self.ancestors(job)
        states = [self.runs(name, event, draft) for name in ancestors]
        # An ancestor that may or may not run is tried both ways: the answer holds only when both agree.
        answers = set()
        for guess in ("success", "skipped"):
            results = {name: guess if state is None else "success" if state else "skipped"
                       for name, state in zip(ancestors, states)}
            answers.add(ci_eval(condition_of(expr or "${{ success() }}"), event, draft, results,
                                self.known(job, event, draft), self.actions, self.unlabeled))
        return answers.pop() if len(answers) == 1 else None

    def steps(self, job):
        """The job's step blocks. An `if:` that goes on to a deeper line is marked CI_IF_GOES_ON, so no read takes its
        first line for the whole test, as condition() does for a job."""
        from all_jobs_passed_rules import step_blocks, steps_part
        return [CI_STEP_IF_ON.sub(r"\1" + CI_IF_GOES_ON + r" \2", step)
                for step in step_blocks(steps_part(self.block(job)))]

    def step_runs(self, job, step, event, draft):
        if event == "merge_group" and self.never_queued(step):
            return False
        expr = self.step_if(job, step, event, draft)
        return True if expr is None else ci_eval(expr, event, draft, dict.fromkeys(self.ancestors(job), "success"),
                                                 self.known(job, event, draft, step), self.actions, self.unlabeled)

    def known(self, job, event, draft, reader=None):
        """ci_eval's `known` for an `if:` of `job`: the value of `steps.S.outputs.X` or `needs.J.outputs.O`, or None.
        `reader`: the step that reads, so a step at or after it has no output yet."""
        def value(ref, queued):
            kind, name, _, output = ref.split(".")
            if kind == "steps":
                from all_jobs_passed_rules import step_key
                steps = self.steps(job)
                ids = [step_key(step, "id") for step in steps]
                if reader in steps and name in ids and ids.index(name) >= steps.index(reader):
                    return ""
                return self.step_output(job, name, output, event, draft, queued)
            if name not in self.needs(job) or self.block(name) is None:
                return None
            state = self.runs(name, event, draft)
            if not state:
                return None if state is None else ""
            mapped = re.search(r"^    outputs:[ \t]*\n(?:(?:      .*)?\n)*?      %s:[ \t]*\$\{\{ *steps\.([\w-]+)\.outputs\."
                               r"([\w-]+) *\}\}[ \t]*$" % re.escape(output), self.block(name) + "\n", re.M)
            return self.step_output(name, mapped.group(1), mapped.group(2), event, draft, queued) if mapped else None
        return value

    def step_output(self, job, step_id, output, event, draft, queued):
        """The value of one output of a step of `job`: "" when the step is skipped, the QUEUE_SCOPE_USES action's own
        answer, on merge_group the answer of the env expression a script writes (flag_value), else None."""
        from all_jobs_passed_rules import step_key, yaml_scalar
        step = next((step for step in self.steps(job) if step_key(step, "id") == step_id), None)
        key = (job, step_id, event, draft)
        if step is None or key in self.reading:
            return None
        if (key, output, queued) in self.outputs:  # each answer is kept, so a step with many readers is judged once
            return self.outputs[key, output, queued]
        self.reading.add(key)
        try:
            answer = self.step_runs(job, step, event, draft)
            if not answer:
                value = None if answer is None else ""
            elif yaml_scalar(step_key(step, "uses") or "") != QUEUE_SCOPE_USES:
                value = self.flag_value(job, step, output) if event == "merge_group" else None
            else:
                value = (queue_scope_outputs(ACTIONS_DIR, event, draft, queued) or {}).get(output)
        finally:
            self.reading.discard(key)
        self.outputs[key, output, queued] = value
        return value

    def flag_value(self, job, step, output):
        """"true" or "false" for an output that `step`'s script writes from one `env:` value that is a test, judged on
        merge_group. None when it is not so written, or the test's answer depends on a value that is not read."""
        from all_jobs_passed_rules import yaml_scalar
        from workflow_steps import step_map
        variable = ci_written_variable(ci_whole_script(step), output)
        whole = CI_EXPR.fullmatch(yaml_scalar(step_map(step, "env").get(variable, ""))) if variable else None
        if not whole or not ci_is_test(whole.group(1).strip()):
            return None
        answer = ci_eval(whole.group(1).strip(), "merge_group", False, dict.fromkeys(self.ancestors(job), "success"),
                         self.known(job, "merge_group", False, step), self.actions, self.unlabeled)
        return None if answer is None else str(answer).lower()

    def step_weight(self, job, step, root, files):
        """ci_run_weight of the step's script, in its `working-directory`. None when a `defaults:` or job-level one
        moves it, or the script cannot be read whole."""
        from all_jobs_passed_rules import step_key, yaml_scalar
        script = ci_whole_script(step)
        if script is None:
            return None
        folder = step_key(step, "working-directory")
        if folder is None:
            head = re.split(r"^    steps:[ \t]*$", self.block(job), flags=re.M)[0]
            defaults = ci_block(self.text, "defaults")
            moved = "working-directory:" in "\n".join([head, *(defaults[1] if defaults else [])])
            folder = None if moved else ""
        else:
            folder = ci_folder(".", yaml_scalar(folder))
        return None if folder is None else ci_run_weight(script, root, files, folder)

    def scope_narrowing(self, job, step):
        """`J.O` when the unread part of `step`'s `if:` is a scope output O of the job J that leaves the step running when
        O is empty or 'true', and J computes O on a merge_group run from a base that is set there. Else None. J's script
        is read only for whether it expands that base."""
        from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB, step_key, unwrap, yaml_scalar
        from workflow_steps import step_map
        inner = unwrap(step_key(step, "if")) or ""
        if inner == "env.WORK == 'true'":
            block = self.block(job)
            found = re.search(r"^    env:[ \t]*\n(?:(?:      .*)?\n)*?      WORK:[ \t]*(.*?)[ \t]*$", block + "\n", re.M)
            value = yaml_scalar(found.group(1)) if found else ""
            overridden = "WORK" in step_map(step, "env") or ("GITHUB_ENV" in block and re.search(r"\bWORK=", block))
            if overridden or not CI_WORK.fullmatch(value):
                return None
            inner = unwrap(value)
        refs = set(re.findall(r"\bneeds\.([\w-]+)\.outputs\.([\w-]+)", inner))
        if len(refs) != 1:
            return None
        name, output = refs.pop()
        status = re.search(r"!\s*cancelled\(\)|\balways\(\)", self.condition(job) or "")
        if name not in self.needs(job) or self.block(name) is None or not (status or name in self.needs(ALL_JOBS_PASSED_JOB)):
            return None
        results = dict.fromkeys(self.ancestors(job), "success")
        ref = "needs.%s.outputs.%s" % (name, output)
        for value in ("", "true"):
            known = lambda read, queued: value if read == ref else None
            if ci_eval(inner, "merge_group", False, results, known, self.actions, self.unlabeled) is not True:
                return None
        mapped = re.search(r"^    outputs:[ \t]*\n(?:(?:      .*)?\n)*?      %s:[ \t]*\$\{\{ *steps\.([\w-]+)\.outputs\."
                           r"[\w-]+ *\}\}[ \t]*$" % re.escape(output), self.block(name) + "\n", re.M)
        source = mapped and next((s for s in self.steps(name) if step_key(s, "id") == mapped.group(1)), None)
        if not source or not self.runs(name, "merge_group", False) or self.step_runs(name, source, "merge_group", False) is not True:
            return None
        segments = split_segments(strip_heredoc_bodies(ci_script(source)))  # a comment is in no segment
        for var, raw in step_map(source, "env").items():
            expr = CI_EXPR.fullmatch(yaml_scalar(raw))
            if (expr and CI_BASE_REF.search(expr.group(1)) and ci_base_value(expr.group(1))
                    and any(ci_uses_in(segment, var) for segment in segments)):
                return "%s.%s" % (name, output)
        return None

    def matrix_leg_runs(self, job, step):
        """True when the step's `if:` tests only a `matrix.` value and some leg of the job's literal matrix passes it. A
        matrix with `exclude:` can drop that leg, so it is not read."""
        from all_jobs_passed_rules import step_key
        found = CI_MATRIX_IF.fullmatch((step_key(step, "if") or "").strip())
        matrix = found and re.search(r"^    strategy:[ \t]*\n(?:(?:      .*)?\n)*?      matrix:[ \t]*\n((?:(?:        .*)?\n)+)",
                                     self.block(job) + "\n", re.M)
        if not matrix:
            return False
        key, op, literal = found.groups()
        lines = [line for line in matrix.group(1).split("\n") if line.strip()]
        if not lines or any(re.match(r"""["']?exclude["']?:""", line.strip()) for line in lines):
            return False
        depth = len(lines[0]) - len(lines[0].lstrip())
        for at, line in enumerate(lines):
            entry = re.fullmatch(r" {%d}%s:[ \t]*(.*?)[ \t]*" % (depth, re.escape(key)), line)
            if entry:
                under = itertools.takewhile(lambda later: len(later) - len(later.lstrip()) > depth
                                            or later.lstrip().startswith("- "), lines[at + 1:])
                values = ci_list(entry.group(1), list(under))
                return any((value == literal.strip("'")) == (op == "==") for value in values or ())
        return False

    def never_queued(self, step):
        """True when one part of the `&&` chain of the step's `if:`, which holds no `||` and no grouping, is false on
        every merge_group run: a push, or in a workflow that no other can call, a hand-started run or one of its
        inputs."""
        from all_jobs_passed_rules import step_key, unwrap
        inner = unwrap(step_key(step, "if")) or ""
        bare = re.sub(r"\b\w+\(\)", "", re.sub(r"'[^']*'", "", inner))
        if "||" in bare or "(" in bare or inner.startswith(CI_IF_GOES_ON):
            return False
        parts = [part.strip() for part in inner.split("&&")]
        if "github.event_name == 'push'" in parts:
            return True
        events = ci_triggers(self.text)
        if events is None or "workflow_call" in events:  # a caller sets the inputs
            return False
        return any(part == "github.event_name == 'workflow_dispatch'" or re.fullmatch(r"inputs\.[\w-]+", part)
                   for part in parts)

    def push_only(self, job, step):
        """True when the step is never_queued and each read of its outputs is one that is judged (outputs_judged), where
        they are empty."""
        return self.never_queued(step) and self.outputs_judged(job, step)

    def outputs_judged(self, job, step, output=None):
        """True when an output is read only in places that this group evaluates: the outputs of `step` of `job`, or with
        `output`, that output of `job` itself. A job output that hands a read on is followed, over any number of jobs.
        Each answer is kept, and a cycle of reads is not judged."""
        from all_jobs_passed_rules import step_key, yaml_scalar
        number = None if output else yaml_scalar(step_key(step, "id") or "")
        if number == "":
            return True
        key = (job, number, output)
        if key not in self.judged:
            self.judged[key] = False  # what a cycle reads
            self.judged[key] = self._outputs_judged(job, number, output)
        return self.judged[key]

    def _outputs_judged(self, job, number, output):
        if output is None:
            read, readers = r"\bsteps\.%s\." % re.escape(number), [job]
            if re.search(read, ci_unjudged(self.unjudged(job, read))):
                return False
        else:
            read, readers = r"\bneeds\.%s\.outputs\.%s(?![\w-])" % (re.escape(job), re.escape(output)), ci_job_names(self.text)
            if readers is None:
                return False
            rest = self.text
            for name in readers:
                rest = rest.replace(self.block(name), self.unjudged(name, read))
            if re.search(read, ci_unjudged(rest)):
                return False
        return all(name and self.outputs_judged(reader, None, name)
                   for reader in readers for name in self.handed_on(reader, read))

    def handed_on(self, job, read):
        """The names under which the job's `outputs:` map hands on a value that matches `read`, None for one whose name
        is not read."""
        found = re.search(r"^    outputs:[ \t]*\n((?:(?:     .*)?\n)+)", self.block(job) + "\n", re.M)
        lines = [line for line in found.group(1).split("\n") if line.strip()] if found else []
        entries = []
        for line in lines:
            if entries and len(line) - len(line.lstrip()) > len(lines[0]) - len(lines[0].lstrip()):
                entries[-1] += "\n" + line
            else:
                entries.append(line)
        keys = [re.match(r" *([\w-]+):", entry) for entry in entries if re.search(read, entry)]
        return [key and key.group(1) for key in keys]

    def unjudged(self, job, read):
        """The job's block without the step `env:` entries that match `read` and whose value is judged: those of a step
        that no queue run starts, and those of a gate (env_judged)."""
        from all_jobs_passed_rules import step_blocks, steps_part
        from workflow_steps import step_map
        block = self.block(job)
        for raw, step in zip(step_blocks(steps_part(block)), self.steps(job)):
            cut, never = raw, self.never_queued(step)
            for var, value in step_map(step, "env").items():
                if re.search(read, value) and (never or self.env_judged(job, step, var)):
                    cut = re.sub(r"(?m)^ {9,}%s[ \t]*:.*$" % re.escape(var), "", cut, count=1)
            block = block.replace(raw, cut)
        return block

    def env_judged(self, job, step, var):
        """True when the one use of the step's `env:` value `var` is a write that flag_value judges: a test, written as
        one output that is itself read only where judged, by a script whose other lines only test and print."""
        from all_jobs_passed_rules import yaml_scalar
        from workflow_steps import step_map
        script = ci_whole_script(step)
        whole = CI_EXPR.fullmatch(yaml_scalar(step_map(step, "env").get(var, "")))
        if script is None or not whole or not ci_is_test(whole.group(1).strip()):
            return False
        write = re.compile(r'echo "([\w-]+)=\$\{?%s\}?" >> "?\$\{?GITHUB_OUTPUT\}?"?[ \t]*' % re.escape(var))
        lines = script.split("\n")
        writes = [found for found in map(write.fullmatch, lines) if found]
        if len(writes) != 1 or ci_written_variable(script, writes[0].group(1)) != var:
            return False
        return (ci_inert("\n".join(line for line in lines if not write.fullmatch(line)))
                and self.outputs_judged(job, step))

    def draft_load(self, job, root, files, lint_job=False, quoted=frozenset):
        """(grade, why) for a needed job that starts on a draft pull request. A gap is a shown test or build, or any script
        on macOS. What is neither that nor shown to be light is unknown. Off a Mac, a `run:` step whose every resolved
        command is a linter, a shell word or a package install is light. A linter's own config and plugins are not read.
        A step that is not shown to be heavy, off a Mac, is light too in a job of merge.lintJobs (`lint_job`), or when
        `quoted()`, the lines a hand reading quotes (ci_hand_quotes), holds each line of its script."""
        from all_jobs_passed_rules import job_key, step_key, yaml_scalar
        if job_key(self.block(job), "uses"):
            return "unknown", "calls a reusable workflow, which is not read"
        steps = self.steps(job)
        if not steps:
            return "unknown", "has no step that can be read"
        running = [(step, answer) for step in steps
                   for answer in [self.step_runs(job, step, "pull_request", True)] if answer is not False]
        if not running:
            return "pass", "no step runs on a draft"
        macos = names_macos(job_key(self.block(job), "runs-on") or "")
        read_in_if = re.search(r"^ *(?:- )?(?:if|runs-on):.*needs\.%s\.outputs\." % re.escape(job), self.text, re.M)
        outputs = re.search(r"^    outputs:[ \t]*\n((?:(?:      .*)?\n)+)", self.block(job) + "\n", re.M)
        detects = set(re.findall(r"steps\.([\w-]+)\.outputs\.", outputs.group(1))) if outputs else set()
        if macos or not read_in_if:
            detects = set()
        off_mac = ci_runner_off_mac(self.block(job))
        heavy, hidden = False, None
        unweighed = []  # (step, the lines of its script) of each `run:` step not read, for the reading that clears it
        ready, listed = ready_step_names(root, files, self.text, self.block(job), job), False
        for step, answer in running:
            script = step_key(step, "run") is not None
            if yaml_scalar(step_key(step, "name") or "") in ready:  # the ready pass reads it from the draft run
                listed = True
                if not macos:
                    continue
            if (not script or step_key(step, "id") in detects) and ci_light_step(step):
                continue
            if off_mac and not script and CI_DRAFT_LIGHT_USES.fullmatch(yaml_scalar(step_key(step, "uses") or "")):
                continue
            weight = self.step_weight(job, step, root, files) if script and not macos else None
            if weight == "light" and off_mac:
                continue
            label = ci_label(step)
            heavy_step = macos or weight == "heavy" or (script and ci_heavy(step))
            lines = ci_script_lines(step) if script else []
            # Every line: one shared setup line says nothing of the work. A script with no line read is never cleared.
            if not heavy_step and off_mac and (lint_job or (lines and quoted().issuperset(lines))):
                continue
            if answer is None:
                hidden = "has a step `if:` that cannot be read (step %s)" % label
            elif heavy_step:
                heavy = heavy or label
            elif script:
                unweighed.append((label, lines or [label]))
            else:
                hidden = "runs an action of unknown weight (step %s)" % label
        if heavy:
            where = " on macOS" + ("; merge.readyChecks excuses no macOS job" if listed else "")
            if not macos:
                where = " with a test or build step (step %s)" % heavy
                where += "; merge.lintJobs excuses no such step" if lint_job else ""
            return "gap", "runs on a draft%s" % where
        if unweighed:
            why = "has a `run:` step that is not shown to be heavy or light (step %s)" % unweighed[0][0]
            if off_mac:
                quotes = dict.fromkeys(line for _, lines in unweighed for line in lines)
                why += ("; add %s to merge.lintJobs in .github/stamp.json, a list that keeps `checks`, or commit a "
                        "`ci-heavy-on-draft` reading `pass - %s (ran <the git grep that finds each quote>)`, or add "
                        "these quotes to the one it has" % (job, " and ".join('"%s"' % line for line in quotes)))
            else:
                why += "; its `runs-on:` is not shown to be off macOS: write it as a literal label"
            hidden = "%s; and %s" % (hidden, why) if hidden else why
        if hidden:
            return "unknown", "may run on a draft and %s" % hidden
        return "pass", "only detect steps, lint commands and bookkeeping, lint or setup actions run on a draft"

    def rollup_step(self):
        """The rollup's step that uses the shared all-jobs-passed action, which fails on a skipped needed job, else None."""
        from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB, ALL_JOBS_PASSED_USES, REMOTE_ACTION, step_key, yaml_scalar
        return next((step for step in self.steps(ALL_JOBS_PASSED_JOB)
                     if yaml_scalar(step_key(step, "uses") or "").startswith((REMOTE_ACTION + "@", ALL_JOBS_PASSED_USES))), None)

    def skips_named(self):
        """The jobs the rollup step's `scope-skips` input names: a skip of one of them may pass."""
        from all_jobs_passed_rules import step_with
        step = self.rollup_step()
        if step is None:
            return set()
        try:
            got = json.loads(step_with(step, "scope-skips") or "{}")
        except ValueError:
            return set()
        return {name for name, flags in got.items() if flags} if isinstance(got, dict) else set()

    def queue_bases(self, job, room=200):
        """(grade, why) for each diff base a needed job reads that is empty or unreadable on a merge_group run, and for a
        step that may not run there and is not shown to be light. A step only for after a failure or a cancel, only for a
        push or a hand-started run (push_only), narrowed by a scope output (scope_narrowing) or run by one matrix leg is no
        such step. The first such step is named (ci_dropped, at most `room` characters). A script under .github/scripts/
        is not read, so it is not shown to be light here."""
        from all_jobs_passed_rules import step_key
        from workflow_steps import step_map, step_with
        if self.runs(job, "merge_group", False) is False:
            return []
        head = re.split(r"^    steps:[ \t]*$", self.block(job), flags=re.M)[0]
        workflow_env = ci_block(self.text, "env")
        found = ci_base_values("\n".join([head, *(workflow_env[1] if workflow_env else [])]), {}, True)
        steps = self.steps(job)
        if not steps and re.search(r"^    steps:", self.block(job), re.M):
            found.append(("unknown", "its steps cannot be read"))
        dropped = False
        for step in steps:
            answer = self.step_runs(job, step, "merge_group", False)
            if answer is None:
                narrowing = self.scope_narrowing(job, step)
                if narrowing:
                    self.narrowings.add(narrowing)
                if narrowing or self.matrix_leg_runs(job, step):
                    answer = True
            if answer is not True and self.push_only(job, step):
                continue
            after_failure = re.fullmatch(r"(?:\$\{\{)? *(?:failure|cancelled)\(\)(?: *\|\| *(?:failure|cancelled)\(\))* *(?:&&[^|]*?)?(?:\}\})?",
                                         step_key(step, "if") or "")
            if answer is not True and not after_failure and not dropped and not ci_light_step(step, False, skipped=True):
                dropped = True
                found.append(("unknown", ci_dropped(step, room)))
            if answer is not False:
                found += ci_base_values(step, step_with(step), answer is None, ci_whole_script(step), step_map(step, "env"))
        return found


def ci_base_values(text, with_map, unsure, script=None, env=None):
    """(grade, why) for each base expression in `text` that a merge_group run leaves empty or that cannot be read. Only
    a `with:` input shows that an empty value reaches the tool as it is: the shell may guard an env or script value.
    With a step's `script` and `env:`, a value that ci_guarded covers is no finding."""
    found = []
    env = env or {}
    events = ["GITHUB_EVENT_NAME",
              *(name for name, raw in env.items() if re.fullmatch(r"\$\{\{ *github\.event_name *\}\}", raw))]

    def covered(name):
        return script is not None and ci_guarded(script, name, events)

    if CI_BASE_VAR.search(text) and not covered("GITHUB_BASE_REF"):
        found.append(("unknown", "a script reads GITHUB_BASE_REF, which is empty on merge_group"))
    for line in text.split("\n"):
        key = re.match(r"\s*(?:- )?([\w-]+):", line)
        if key and key.group(1) in ("if", "name"):
            continue
        for expr in CI_EXPR.findall(line):
            if not CI_BASE_REF.search(expr) and not (key and CI_BASE_KEY.search(key.group(1))):
                continue
            value, shown = ci_base_value(expr), expr.strip()
            if value is None:
                found.append(("unknown", "diff base `%s` cannot be read" % shown))
            elif value or (key and expr in env.get(key.group(1), "") and expr not in (script or "")
                           and covered(key.group(1))):
                continue
            elif not unsure and any(expr in item for item in with_map.values()):
                found.append(("gap", "diff base `%s` is empty on merge_group" % shown))
            else:
                found.append(("unknown", "diff base `%s` is empty on merge_group unless a script guards it" % shown))
    return found


def ci_ref_value(expr, event):
    """What `expr`, built of base refs, `github.event_name` and fixed texts, evaluates to on a merge_group or
    pull_request run, or None when it reads anything else."""
    from all_jobs_passed_rules import eval_value

    def stands(found):
        ref = found.group(0)
        if event == "merge_group":
            return "'queue-base'" if ".merge_group." in ref else "''"
        return "'pr-base'" if ".pull_request." in ref or ref == "github.base_ref" else "''"

    value = CI_BASE_REF.sub(stands, expr)
    if re.sub(r"'[^']*'|github\.event_name\b|==|!=|&&|\|\||!|\(|\)|\s", "", value):
        return None
    try:
        return eval_value(value, event, "false")
    except Exception:
        return None


def ci_base_value(expr, event="merge_group"):
    """The base `expr` gives on a run of `event`, "" when it is empty, or None when it cannot be read."""
    value = ci_ref_value(expr, event)
    return None if value is None else str(value or "")


def ci_input_value(text):
    """The action input written as `text` on a pull request, or None when an expression in it cannot be read."""
    values = [ci_ref_value(found.group(0)[3:-2], "pull_request") for found in CI_GROUP_EXPR.finditer(text)]
    if any(value is None for value in values) or "${{" in CI_GROUP_EXPR.sub("", text):
        return None
    filled = iter(str(value).lower() if isinstance(value, bool) else str(value) for value in values)
    return CI_GROUP_EXPR.sub(lambda _: next(filled), text)


def ci_waiting(root, files):
    """True when the child declares itself private with `merge.requiredChecks` "none": it runs no CI until compliance."""
    declared = []
    for rel, keys in ((layout.layout()["extras"], ("visibility",)), (".github/stamp.json", ("merge", "requiredChecks"))):
        value = None
        if rel in files:
            try:
                value = json.loads((read(root, rel) or "").lstrip("\ufeff"))
                for key in keys:
                    value = None if value is None else value.get(key)
            except (ValueError, AttributeError):
                raise CannotRun("%s cannot be read as a JSON object" % rel)
        declared.append(value)
    return declared == ["private", "none"]


def label_only(text):
    """True when one uncommented workflow starts on a pull request only for a named label: its one pull_request type is
    `labeled`, and each job has a named-label `if:` test that keeps it off with no label. It is no pull request
    workflow."""
    events, names = ci_triggers(text), ci_job_names(text)
    if events is None or events.get("pull_request") != ["labeled"] or not names:
        return False
    flow = CiWorkflow(text, ("labeled",), True)
    return all(any(test.search(flow.condition(job) or "") for test in (LABEL_TEST, ADDED_LABEL_TEST))
               and flow.runs(job, "pull_request", False) is False for job in names)


def ci_off(root, files):
    """True when CI waits for compliance here: no tracked workflow has a pull_request trigger, label_only ones aside, and
    ci_waiting. A repo whose CI runs on pull requests keeps its gaps. CannotRun when the child waits and a workflow's `on:`
    is not read."""
    unread = None
    for rel in files:
        if not WORKFLOW.match(rel):
            continue
        text = read(root, rel)
        if text is not None:
            text = "\n".join(line.rstrip() for line in uncommented(text.lstrip("\ufeff")))
        events = None if text is None else ci_triggers(text)
        if events is None:
            unread = rel
        elif "pull_request" in events and not label_only(text):
            return False
    if not ci_waiting(root, files):
        return False
    if unread:
        raise CannotRun("%s: whether it runs on pull requests cannot be read" % unread)
    return True


# An expression in a value: a quoted string inside it may hold `}}`.
CI_GROUP_EXPR = re.compile(r"\$\{\{(?:'[^']*'|[^'}]|\}(?!\}))*\}\}")
CI_GROUP_FLOW = re.compile(r"""[{,]\s*["']?group["']?\s*:\s*('(?:[^']|'')*'|"(?:\\.|[^"\\])*"|(?:\$\{\{.*?\}\}|[^,{}])*)""")


def ci_group(found):
    """The group a `concurrency:` names, from its ci_block `found`: the string form, `group:` of the mapping form, or
    None when neither is there."""
    inline, body = found
    if inline.startswith("{"):
        flow = CI_GROUP_FLOW.search(inline)
        value = flow.group(1) if flow else None
    elif inline:
        value = " ".join([inline, *(line.strip() for line in body)])
    else:
        depth = len(body[0]) - len(body[0].lstrip()) if body else 0
        at = next((n for n, line in enumerate(body) if line.startswith(" " * depth + "group:")), None)
        if at is not None:
            tail = itertools.takewhile(lambda line: len(line) - len(line.lstrip()) > depth, body[at + 1:])
            value = " ".join([body[at].strip()[len("group:"):], *(line.strip() for line in tail)])
        elif body and not re.match(r"""\s*["']?[\w-]+["']?:(\s|$)""", body[0]):
            value = " ".join(line.strip() for line in body)
        else:
            value = None
    if value is None:
        return None
    value = re.sub(r"^[|>][+-]?\d?(\s+|$)", "", value.strip()).strip()
    if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].replace("''", "'") if value[0] == "'" else value[1:-1]
    return value


def ci_group_parts(value, names):
    """(fixed texts, expressions) of a group, the texts casefolded: GitHub's concurrency group names are case insensitive
    (docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).
    `names`: {context: text} filled in first. None for a `${{` that does not close."""
    for context, text in names.items():
        value = re.sub(r"(?i)\$\{\{\s*%s\s*\}\}" % re.escape(context), lambda _, t=text: t, value)
    texts = CI_GROUP_EXPR.split(value)
    if any("${{" in text for text in texts):
        return None
    return [text.casefold() for text in texts], CI_GROUP_EXPR.findall(value)


def ci_group_operands(expr):
    """The operands of `expr`'s top-level `||`, each without outer spaces. A `||` in a string or in parentheses is no cut."""
    found, depth, start = [], 0, 0
    for token in re.finditer(r"'[^']*'|\(|\)|\|\|", expr):
        if token.group() == "(":
            depth += 1
        elif token.group() == ")":
            depth -= 1
        elif token.group() == "||" and not depth:
            found.append(expr[start:token.start()].strip())
            start = token.end()
    return found + [expr[start:].strip()]


def ci_group_same(one, two):
    """Whether two `${{ }}` in one place can read the same: True on a pull request, False never, None when not told."""
    one, two = (expr[3:-2].strip().casefold() for expr in (one, two))
    if set(ci_group_operands(one)) & set(ci_group_operands(two)):  # the same text is one shared operand
        return True
    for run, other in ((one, two), (two, one)):
        if run == "github.run_id" and not re.search(r"github\.run_id(?!\w)", other):
            return False  # the number belongs to one run
    return None


def ci_group_could_match(one, two):
    """True when some text fits both lists of fixed texts, where each gap between two texts stands for any text."""
    if len(one) > len(two):
        one, two = two, one
    if len(two) == 1:
        return one == two
    if len(one) == 1:
        return re.fullmatch(".*".join(map(re.escape, two)), one[0], re.S) is not None
    # Both hold an expression, so only the outer texts bind: each middle text fits inside the other side's gap.
    return ((one[0].startswith(two[0]) or two[0].startswith(one[0]))
            and (one[-1].endswith(two[-1]) or two[-1].endswith(one[-1])))


def ci_group_clash(rel, text):
    """[(grade, why, rel)] for each job of the workflow `text` (uncommented) whose concurrency group is, or could be,
    the workflow's own group. GitHub fails such a job at its start, with no step and no log."""
    text = ci_plain_keys(text)
    top = ci_block(text, "concurrency")
    jobs = re.search(r"^jobs:", text, re.M)
    if not top or not jobs:
        return []
    named = ci_block(text, "name")
    name = named[0].strip("\"'") if named and named[0] else rel
    own = ci_group(top)
    whole = None if own is None or own.startswith(("*", "&")) else ci_group_parts(own, {"github.workflow": name})
    section = re.split(r"^(?=[^\s#-])", text[jobs.end():], maxsplit=1, flags=re.M)[0]
    ids = job_ids(section)
    if not ids or len(ids) != len(re.findall(r"^  [^\s-]", section, re.M)):
        return [("unknown", "the jobs cannot all be read, so their concurrency groups are not compared", rel)]
    found = []
    for job in ids:
        lines = (job_block(section, job) or "").split("\n")  # the section alone, so no later key is a job's
        depth = min((len(line) - len(line.lstrip()) for line in lines if line.strip()), default=0)
        block = ci_block("\n".join(line[depth:] if line[:depth].isspace() else line for line in lines), "concurrency")
        if not block:
            continue
        value = ci_group(block)
        parts = None
        if value is not None and not value.startswith(("*", "&")):
            parts = ci_group_parts(value, {"github.workflow": name, "github.job": job})
        if parts is None or whole is None:
            found.append(("unknown", "job %s: its concurrency group or the workflow's cannot be read" % job, rel))
            continue
        matrix = any(re.search(r"(?i)(?<![\w.])matrix\.", expr) for expr in parts[1])
        if not matrix and [not t for t in parts[0]] == [not t for t in whole[0]]:  # expressions in the same places
            same = [ci_group_same(one, two) for one, two in zip(parts[1], whole[1])]
            if parts[0] != whole[0] or False in same:
                continue
            if all(same):
                found.append(("gap", "job %s: its group `%s` is the workflow's own group, so GitHub fails the job at its start" % (job, value), rel))
                continue
        if ci_group_could_match(parts[0], whole[0]):
            found.append(("unknown", "job %s: its group `%s` could read as the workflow's group `%s`" % (job, value, own), rel))
    return found


def ci_lint_jobs(root, files):
    """(the jobs that .github/stamp.json lists in merge.lintJobs, why the list cannot be read or None). No file and no
    key list none: the lint family's default is not the repo's own word."""
    rel = ".github/stamp.json"
    if rel not in files:
        return set(), None
    try:
        listed = (json.loads((read(root, rel) or "").lstrip("\ufeff")).get("merge") or {}).get("lintJobs")
    except (ValueError, AttributeError):
        return set(), "%s cannot be read as a JSON object" % rel
    if listed is None:
        return set(), None
    if not isinstance(listed, list) or not all(isinstance(name, str) for name in listed):
        return set(), "merge.lintJobs in %s is not a list of job names" % rel
    folder = os.path.join(os.path.dirname(HERE), "merge")
    if folder not in sys.path:
        sys.path.append(folder)
    import merge  # the one home of LINT_JOB; loaded only for a child with a list
    if merge.LINT_JOB not in listed:
        return set(), "merge.lintJobs in %s lacks `%s`, so the merge tool refuses the list" % (rel, merge.LINT_JOB)
    return set(listed), None


def ci_hand_quotes(root):
    """The script lines that the child's committed, fresh `pass` reading of the row ci-heavy-on-draft quotes, joined by
    `" and "`, by the rules of every hand reading (strict_hand). Empty when the reading does not hold."""
    row, passed = "ci-heavy-on-draft", {}
    try:
        faults = strict_hand(root, layout.repo_name(root), only=row, passed=passed)[0]
        card = layout.path(root, "scorecard")
    except (CannotRun, layout.LayoutError):
        return frozenset()
    done = git_ok(root, "diff", "--quiet", "HEAD", "--", card)
    if faults or row not in passed or done is None or done.returncode != 0:
        return frozenset()
    return frozenset(re.sub(r"^(?:- )?run:[ \t]+", "", quote.strip()) for quote in passed[row][1:-1].split('" and "'))


# The `scope-flag` item (skill ci-hygiene, steps 3, 16 and 19): the events other than a pull request that start a scope test.
CI_OTHER_EVENTS = (("push", "a push"), ("schedule", "the daily run"), ("workflow_dispatch", "a hand-started run"))
CI_ENV_REF = re.compile(r"(?<![\w.])env\.(\w+)(?:\s*(==|!=)\s*'(true|false)')?")
CI_MATRIX_TEST = re.compile(r"matrix\.[\w.-]+(\s*(==|!=)\s*('[^']*'|[\w.]+))?")
CI_EVENT_EXPR = re.compile(r"\$\{\{\s*github\.event_name\s*\}\}")
CI_OUTPUT_NAME = r"(?:^|\n|\\n)%s=(.*?)(?=\n|\\n|$)"  # `name=value` in the text an `echo` or a `printf` writes
CI_NOT_THE_OUTPUT = re.compile(r">&2|/dev/null|GITHUB_(?:STEP_SUMMARY|ENV)")


def ci_scope_expr(flow, job, expr, step=""):
    """An `if:` without `${{ }}`, each `env.NAME` that the file sets put in as its test or its text, and each `matrix.`
    comparison read as true."""
    from all_jobs_passed_rules import unwrap
    env = {**env_values(flow.text, 0), **env_values(flow.block(job), 4), **env_values(step, 8)}

    def value(found):
        text = env.get(found.group(1))
        compared = found.group(2)
        if text is None:
            return found.group(0)
        whole = CI_EXPR.fullmatch(text)
        if not whole:
            return found.group(0) if "${{" in text or "'" in text else "'%s'%s" % (text, found.group(0)[len("env.") + len(found.group(1)):])
        inner = whole.group(1).strip()
        # An env value is a string, so a test compared with 'true' or 'false' is the test itself, or its negation.
        if compared and ci_is_test(inner):
            return "%s(%s)" % ("" if (compared == "==") == (found.group(3) == "true") else "!", inner)
        return "(%s)%s" % (inner, found.group(0)[len("env.") + len(found.group(1)):])

    return CI_MATRIX_TEST.sub("True", CI_ENV_REF.sub(value, unwrap(expr) or ""))


def ci_event_test(words, names, event):
    """(holds, names the event) for one `[ "$EVENT" = x ]` test on a run of `event`, else None. `names`: the variables that
    hold the event."""
    if words[:1] in (["["], ["[["]):
        words = words[1:-1]
    elif words[:1] == ["test"]:
        words = words[1:]
    else:
        return None
    if len(words) != 3 or words[1] not in ("=", "==", "!="):
        return None
    for variable, literal in ((words[0], words[2]), (words[2], words[0])):
        if variable.strip("${}") in names and variable.startswith("$"):
            same = literal == event
            return same != (words[1] == "!="), same and words[1] != "!="
    return None


def ci_written_flag(script, env, output, event):
    """(value, set by a branch that names the event) of the output `output` after `script` runs on `event`. The value: the
    text written, "" when nothing writes it, None when that cannot be read. Only an `if` on the event's name picks its arm:
    any other block is skipped. The assignment above it stands, unless the block may change an off value: then the value
    cannot be read. `env`: {name: value or None} at the start."""
    if "GITHUB_OUTPUT" not in script or ("<<" in script and re.search(r"<<-?\s*[\"']?\w+[^\n]*GITHUB_OUTPUT|GITHUB_OUTPUT[^\n]*<<", script)):
        return None, False
    ends = []
    text = "\n".join(uncommented(strip_heredoc_bodies(CI_EVENT_EXPR.sub("$GITHUB_EVENT_NAME", script))))
    segments = [segment.strip() for segment in split_segments(text, ends)]
    names = {"GITHUB_EVENT_NAME"} | {name for name, value in env.items() if value == event}
    values = dict(env)
    frames = []  # [kind "event", "case" or "other", this arm runs, an arm ran, this arm names the event]
    value, explicit, written, maybe = "", False, False, False
    explicits = set()
    condition = None  # [the keyword, its tests so far, only `||` joins them]
    chain = None  # (the status of an `&&` and `||` list so far: True, False or "unread"; the operator before the next command)

    def reading(word):
        return re.sub(r"\$\{(\w+)\}|\$(\w+)", lambda m: values.get(m.group(1) or m.group(2)) or "\0", word)

    for segment, end in zip(segments, ends):
        while True:
            case = re.match(r"case\s+.*?\sin(?=\s|$)\s*", segment)  # in this loop: it may follow `do` or `then`
            if case:
                frames.append(["case", True, True, False])
                segment = segment[case.end():]
                continue
            if any(frame[0] == "case" for frame in frames):
                segment = re.sub(r"^\(?[^\s()\"'$=]*\)(?:\s+|$)", "", segment)  # an arm's pattern
            head = re.match(r"(then|do|else|fi|done|esac|\{|\})(?:\s+|$)", segment)
            if not head:
                break
            word, segment = head.group(1), segment[head.end():]
            if word in ("fi", "done", "esac") and frames:
                frames.pop()
            elif word == "else" and frames:
                frames[-1][1], frames[-1][3] = not frames[-1][2], False
        opens = re.match(r"(if|elif|while|until|for)\s+", segment)
        if opens or condition:
            if opens:
                condition = [opens.group(1), [], True]
                segment = segment[opens.end():]
            words = segment_tokens(strip_redirections(segment)) or []
            condition[1].append(ci_event_test(words, names, event))
            if end in ("&&", "||", "|"):
                condition[2] = condition[2] and end == "||"
                continue
            keyword, tests, joined = condition
            condition = None
            events = [test for test in tests if test]
            holds = any(test[0] for test in events)
            # In an `||` list, one event test that holds is enough, whatever the other tests say.
            known = keyword in ("if", "elif") and joined and (holds or len(events) == len(tests))
            holds, named = known and holds, known and any(test[1] for test in events)
            if keyword != "elif":
                frames.append(["event" if known else "other", holds, holds, named])
            elif frames:
                if not known:
                    frames[-1][0] = "other"
                else:
                    frames[-1][1], frames[-1][3] = holds and not frames[-1][2], named
                    frames[-1][2] = frames[-1][2] or holds
            continue
        if not segment:
            continue
        hung, chain = chain, None
        status, operator = hung or (None, None)
        runs = True if not hung else "unread" if status == "unread" else status == (operator == "&&")
        blind = any(frame[0] in ("other", "case") for frame in frames)
        unread = blind or runs == "unread"
        if any(frame[0] == "event" and not frame[1] for frame in frames) or runs is False:
            chain = (status, end) if hung and end in ("&&", "||") else None
            continue
        words = segment_tokens(strip_redirections(segment))
        if words is None:
            maybe = maybe or "GITHUB_OUTPUT" in segment or output in segment
            continue
        test = ci_event_test(words, names, event)
        if end in ("&&", "||"):
            answer = "unread" if test is None or blind else test[0]
            # A command that may not run leaves the status known only when both ways give it.
            if runs == "unread" and answer is not (operator == "||"):
                answer = "unread"
            chain = (answer, end)
        if test is not None:
            continue
        if words[:1] in (["export"], ["local"], ["readonly"]):
            words = words[1:]
        if words and all(ASSIGNMENT.match(word) for word in words):
            for word in words:
                name, _, raw = word.partition("=")
                read_value = None if "$(" in raw or "`" in raw else reading(raw)
                read_value = None if read_value is None or "\0" in read_value else read_value
                if unread:
                    if values.get(name) not in ("true", read_value):
                        values[name] = None
                else:
                    values[name] = read_value
                    if any(frame[0] == "event" and frame[3] for frame in frames):
                        explicits.add(name)
                    else:
                        explicits.discard(name)
                    if raw in ("$GITHUB_EVENT_NAME", "${GITHUB_EVENT_NAME}"):
                        names.add(name)
            continue
        if words[:1] == ["exit"] and not unread:
            break
        found, opaque = None, False
        if words[:1] in (["echo"], ["printf"]) and not CI_NOT_THE_OUTPUT.search(segment):
            args = [word for word in words[1:] if word not in ("-e", "-n", "--")]
            said = " ".join(args)
            if words[0] == "printf" and args:
                rest = iter(args[1:])
                said = re.sub(r"%s", lambda m: next(rest, ""), args[0])
            found = re.findall(CI_OUTPUT_NAME % re.escape(output), said)
            opaque = not found and "GITHUB_OUTPUT" in segment and not re.match(r"[\w-]+=", said)
        elif "GITHUB_OUTPUT" in segment and words:
            opaque = True
        if not found and not opaque:
            continue
        if unread:
            maybe = True
            if written and value != "true" and (opaque or found[-1] != value):
                value = None
            continue
        if opaque:
            value, explicit, written = None, False, True
            continue
        raw = found[-1]
        read_value = None if "$(" in raw or "`" in raw else reading(raw)
        value = None if read_value is None or "\0" in read_value else read_value
        written = True
        source = re.fullmatch(r"\$\{?(\w+)\}?", raw)
        explicit = any(frame[0] == "event" and frame[3] for frame in frames) or bool(source and source.group(1) in explicits)
    if not written and maybe:
        return None, False
    return value, explicit


def ci_env_value(flow, job, inner, event, seen):
    """("true" or "false", or None when it cannot be told, a source of it is not read) of the `env:` test `inner` of `job`
    on a run of `event`. A source that is not read stands as empty, and then only "true" is an answer."""
    refs = list(dict.fromkeys(CI_OUTPUT_REF.findall(inner)))
    read_as = {ref: ci_flag_default(flow, ref, job, event, seen) for ref in refs}
    values = {ref: value for ref, (value, _, _) in read_as.items()}
    unread = any(program for _, _, program in read_as.values())
    answer = ci_scope_eval(flow, job, inner, event, values)
    if answer is None:
        answer = ci_scope_eval(flow, job, inner, event, {ref: value or "" for ref, value in values.items()}) or None
    return (None if answer is None else str(answer).lower()), unread


def ci_flag_default(flow, ref, job, event, seen=()):
    """(value, set by a branch that names the event, the program that sets it is not read) of the output `ref` that job `job`
    reads, on a run of `event`."""
    from all_jobs_passed_rules import step_key, yaml_scalar
    from workflow_steps import step_map
    if (ref, job) in seen:
        return None, False, True
    seen = (*seen, (ref, job))
    kind, name, _, output = ref.split(".")
    fallback = None
    if kind == "needs":
        if name not in flow.needs(job) or flow.block(name) is None:
            return None, False, True
        runs = flow.runs(name, event, False)
        if not runs:
            return (None if runs is None else ""), False, runs is None
        mapped = re.search(r"^    outputs:[ \t]*\n(?:(?:      .*)?\n)*?      %s:[ \t]*\$\{\{ *steps\.([\w-]+)\.outputs\."
                           r"([\w-]+) *(?:\|\| *'([^']*)' *)?\}\}[ \t]*$" % re.escape(output), flow.block(name) + "\n", re.M)
        if not mapped:
            return None, False, True
        job, name, output, fallback = name, mapped.group(1), mapped.group(2), mapped.group(3)
    step = next((step for step in flow.steps(job) if step_key(step, "id") == name), None)
    if step is None:
        return None, False, True
    runs = flow.step_runs(job, step, event, False)
    if step_key(step, "run") is None:  # an action's output, such as a cache hit, is no scope script's
        value, explicit, unread = ("" if runs is False else None), False, False
    elif not runs:
        value, explicit, unread = (None if runs is None else ""), False, runs is None
    elif step_key(step, "shell") not in (None, "bash", "sh") \
            and "hang-shell" not in (step_key(step, "shell") or ""):
        value, explicit, unread = None, False, True
    else:
        env, guessed = {}, False
        for key, raw in {**env_values(flow.text, 0), **env_values(flow.block(job), 4), **step_map(step, "env")}.items():
            text = yaml_scalar(raw)
            whole = CI_EXPR.fullmatch(text)
            if not whole:
                env[key] = None if "${{" in text else text
                continue
            inner = whole.group(1).strip()
            if inner == "github.event_name":
                env[key] = event
            elif ci_is_test(inner):
                env[key], unread = ci_env_value(flow, job, inner, event, seen)
                guessed = guessed or unread
            else:
                env[key] = None
        script = ci_script(step)
        value, explicit = ci_written_flag(script, env, output, event)
        unread = value is None or guessed
    if value == "" and fallback is not None:
        value = fallback
    return value, explicit, unread


def ci_scope_eval(flow, job, inner, event, values, results=None):
    """ci_eval of the prepared `if:` `inner` of `job`, each output ref read from `values` ({ref: value, None to try all})."""
    return ci_eval(inner, event, False, results or dict.fromkeys(flow.ancestors(job), "success"),
                   lambda ref, queued: values.get(ref))


def ci_gated(flow, job, inner, event, refs):
    """False when the `if:` stays off on `event` for every value its outputs can take but an exact 'false': the event, not
    the scope, turns it off. A test that reads 'false' beside another output is a partner step."""
    values = [value for value in dict.fromkeys(["true", ""] + re.findall(r"'([^']*)'", inner)) if value != "false"]
    if len(refs) > CI_MAX_OUTPUTS:
        return True
    return any(ci_scope_eval(flow, job, inner, event, dict(zip(refs, picked))) is not False
               for picked in itertools.product(values, repeat=len(refs)))


def ci_conjuncts(inner):
    """The tests that `&&` joins in the expression `inner`, through enclosing parentheses, each as written."""
    text = inner.strip()
    parts, depth, start, enclosed = [], 0, 0, text.startswith("(") and text.endswith(")")
    for found in re.finditer(r"'[^']*'|\(|\)|&&|\|\|", text):
        token = found.group(0)
        if token in ("(", ")"):
            depth += 1 if token == "(" else -1
            enclosed = enclosed and (depth > 0 or found.end() == len(text))
        elif depth == 0 and token == "||":
            return [text]
        elif depth == 0 and token == "&&":
            parts.append(text[start:found.start()])
            start = found.end()
    if parts:
        return [test for part in (*parts, text[start:]) for test in ci_conjuncts(part)]
    return ci_conjuncts(text[1:-1]) if enclosed else [text]


def ci_failing_test(flow, job, inner, event, values):
    """The test of the `if:` `inner` that reads an output and is not shown to hold on `values`, an unread one as empty. A
    widening of this test alone keeps each comparison as written. `inner` when no one test is it."""
    empty = {ref: value or "" for ref, value in values.items()}
    return next((test for test in ci_conjuncts(inner) if CI_OUTPUT_REF.search(test)
                 and (ci_unread(test, event) or ci_scope_eval(flow, job, test, event, empty) is not True)), inner)


def ci_scope_judge(flow, job, inner, event):
    """(grade, ref, what the ref holds, pushed off, unread refs, failing test) of one `if:` of `job` on a run of `event`, or
    None when it reads no output. `pushed off`: the outputs that a push branch of the scope script sets to 'false'."""
    refs = list(dict.fromkeys(CI_OUTPUT_REF.findall(inner)))
    if not refs:
        return None
    if ci_unread(inner, event):
        test = ci_failing_test(flow, job, inner, event, {})
        return "unknown", CI_OUTPUT_REF.findall(test)[0], None, [], [], test
    if not ci_gated(flow, job, inner, event, refs):
        return None
    read_as = {ref: ci_flag_default(flow, ref, job, event) for ref in refs}
    values = {ref: value for ref, (value, _, _) in read_as.items()}
    unread = [ref for ref, (_, _, program) in read_as.items() if program]
    pushed = []
    if event == "push":
        pushed = [ref for ref, (value, explicit, _) in read_as.items() if value == "false" and explicit]
        values.update(dict.fromkeys(pushed, "true"))
    answer = ci_scope_eval(flow, job, inner, event, values)
    test = ci_failing_test(flow, job, inner, event, values)
    named = CI_OUTPUT_REF.findall(test)
    if answer is None:  # an unread output stands as empty: what the test reads when nothing sets it
        answer = ci_scope_eval(flow, job, inner, event, {ref: "" if value is None else value for ref, value in values.items()})
        if answer is not True:
            ref = next((ref for ref in named if values[ref] is None), named[0])
            return "unknown", ref, None, pushed, unread, test
    if answer:
        return "pass", None, None, pushed, unread, None
    ref = next((ref for ref in named if values[ref] not in (None, "true")), named[0])
    return "gap", ref, values[ref], pushed, unread, test


def ci_scope_flags(flow, needed, events, rollup):
    """[(grade, why)] of the `scope-flag` item of one workflow that holds the rollup: the needed jobs and steps that a scope
    output turns off on an event of CI_OTHER_EVENTS or on a failed scope job."""
    from all_jobs_passed_rules import step_key
    from test_windows_split import condition_of
    said = dict(CI_OTHER_EVENTS)
    lines, pushed_off, unread_scripts, failed = {}, [], [], []
    for job in needed:
        if flow.block(job) is None:
            continue
        steps = [step for step in flow.steps(job) if not ci_light_step(step, False, skipped=True)]
        if not steps and flow.steps(job):
            continue
        head = flow.condition(job)
        job_if = ci_scope_expr(flow, job, condition_of(head)) if head else ""
        for event, _ in CI_OTHER_EVENTS:
            if event not in events:
                continue
            tests = [(None, job_if)] if CI_OUTPUT_REF.search(job_if) else []
            if not tests and flow.runs(job, event, False) is False:
                continue
            tests += [(step, ci_scope_expr(flow, job, step_key(step, "if"), step)) for step in steps if step_key(step, "if")]
            for step, inner in tests:
                found = ci_scope_judge(flow, job, inner, event)
                if found is None:
                    if step is None:
                        break
                    continue
                grade, ref, value, pushed, unread, test = found
                pushed_off += [name.split(".")[3] for name in pushed]
                unread_scripts += [name.split(".")[3] for name in unread]
                if grade != "pass":
                    jobs, when = lines.setdefault((grade, ref, value, test), ({}, []))
                    jobs.setdefault(job, None if step is None else ci_label(step)[:40])
                    when.append(said[event])
                    if step is None:
                        break
        # A failed scope job: only where the rollup does not need it does the run stay green.
        for scope in flow.needs(job):
            if scope in flow.needs(rollup) or flow.block(scope) is None or "needs.%s.outputs." % scope not in job_if + " ".join(
                    ci_scope_expr(flow, job, step_key(step, "if"), step) for step in steps):
                continue
            results = dict.fromkeys(flow.ancestors(job), "success")
            results[scope] = "failure"
            event = next((name for name in ("pull_request", *said) if name in events), "push")
            empty = lambda ref, queued: "" if ref.startswith("needs.%s.outputs." % scope) else None
            job_skips = ci_eval(condition_of(head or "${{ success() }}"), event, False, results, empty) is False
            if job_skips and flow.rollup_step() is not None and job not in flow.skips_named():
                continue  # the rollup fails on the skipped job, so the run is red
            for step in steps:
                expr = step_key(step, "if")
                off = expr and ci_eval(ci_scope_expr(flow, job, expr, step), event, False, results, empty) is False
                if job_skips or off:
                    failed.append(("gap", "job %s: step %s skips when job %s fails, and %s does not need %s, so that check stays "
                                   "green; add %s to its `needs:`" % (job, ci_label(step)[:40], scope, rollup, scope, scope)))
                    break
    found = []
    for (grade, ref, value, test), (jobs, when) in lines.items():
        job, label = next(iter(jobs.items()))
        start = "job %s" % job if label is None else "job %s: step %s" % (job, label)
        if len(jobs) > 1:
            start = "%d jobs, the first %s," % (len(jobs), start)
        edit = "write that test as `(%s || github.event_name != 'pull_request')`" % test
        when = " and ".join(dict.fromkeys(when))
        if grade == "gap":
            held = "is empty there" if value == "" else "is '%s' there by default" % value
            found.append(("gap", "%s skips on %s: `%s` %s; %s" % (start, when, ref, held, edit)))
        else:
            found.append(("unknown", "%s may skip on %s: what sets `%s` cannot be read; %s" % (start, when, ref, edit)))
    found += dict.fromkeys(failed)
    if found:
        return found
    fine = "no scope flag turns a check off on a push, a daily run or a hand-started run"
    if pushed_off:
        fine += "; the scope script itself turns off on a push: %s" % ", ".join(dict.fromkeys(pushed_off))
    if unread_scripts:
        fine += "; a scope script is not read for: %s" % ", ".join(dict.fromkeys(unread_scripts))
    return [("pass", fine)]


def ci_items(root, files, rel, flow):
    """(item lines, grades) for one workflow that holds the rollup."""
    from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB as rollup  # lazy, as in ci_eval
    items = []
    events = ci_triggers(flow.text)
    if events is None:
        items.append(("pull-request", "unknown", "`on:` has a shape that is not read"))
    elif "pull_request" not in events:
        try:
            if ci_off(root, files):
                items.append(("pull-request", "known gap", "waits for compliance: private repo, no required check"))
            else:
                items.append(("pull-request", "gap", "no pull_request trigger"))
        except CannotRun as err:
            items.append(("pull-request", "unknown", str(err)))
    else:
        lacks = [kind for kind in CI_EVENT_TYPES if kind not in (events["pull_request"] or [])]
        if lacks:
            items.append(("pull-request", "gap", "pull_request types lack %s" % ", ".join(lacks)))

    found = ci_block(flow.text, "concurrency")
    group = ci_group(found) or "" if found else ""
    if "github.event.pull_request.draft" not in group:
        items.append(("draft-skip", "gap", "the concurrency group lacks the draft state"))
    needed = flow.needs(rollup)
    if not needed:
        items.append(("draft-skip", "unknown", "%s needs no job that can be read" % rollup))
    lint_jobs, unread = ci_lint_jobs(root, files)
    if unread:
        items.append(("draft-skip", "unknown", unread))
    quoted = functools.lru_cache(maxsize=None)(lambda: ci_hand_quotes(root))  # read once, only for a step not weighed
    for job in needed:
        state = flow.runs(job, "pull_request", True)
        if state is None:
            items.append(("draft-skip", "unknown", "job %s: its `if:` or a job it needs cannot be read, or depends on an output" % job))
        elif state:
            grade, why = flow.draft_load(job, root, files, job in lint_jobs, quoted)
            if grade != "pass":
                items.append(("draft-skip", grade, "job %s %s" % (job, why)))

    if events is None:
        items.append(("queue-ready", "unknown", "`on:` has a shape that is not read"))
    elif "merge_group" not in events:
        try:
            if ci_off(root, files):
                items.append(("queue-ready", "known gap", "waits for compliance: private repo, no required check"))
            else:
                items.append(("queue-ready", "gap", "no merge_group trigger"))
        except CannotRun as err:
            items.append(("queue-ready", "unknown", str(err)))
    state = flow.runs(rollup, "merge_group", False)
    if state is None:
        items.append(("queue-ready", "unknown", "the %s `if:` cannot be read" % rollup))
    elif not state:
        items.append(("queue-ready", "gap", "%s does not run on merge_group" % rollup))
    for job in needed:
        if flow.block(job) is not None:
            state = flow.runs(job, "merge_group", False)
            if state is None:
                items.append(("queue-ready", "unknown", "job %s: whether it runs on merge_group cannot be read" % job))
            elif not state and job not in flow.skips_named():
                items.append(("queue-ready", "gap", "job %s skips on merge_group, so the rollup fails there" % job))
            room = 300 - len("  queue-ready: unknown - job %s:  (%s)" % (job, rel))
            items += [("queue-ready", grade, "job %s: %s" % (job, why)) for grade, why in flow.queue_bases(job, room)]
    items += [("scope-flag", grade, why) for grade, why in ci_scope_flags(flow, needed, events or {}, rollup)]
    for name, fine in (("pull-request", "runs on ready_for_review"), ("draft-skip", "a draft runs no heavy needed job"),
                       ("queue-ready", "merge_group trigger, rollup and diff bases read well"
                        + "".join("; narrowed by %s; its script is not read" % n for n in sorted(flow.narrowings)))):
        if not any(item[0] == name for item in items):
            items.append((name, "pass", fine))
    return ["  %s: %s - %s (%s)" % (name, grade, why, rel) for name, grade, why in items], {item[1] for item in items}


# The path expression a `shell:` hang-shell line must run (decision hang-stop). A child has no bin/hang-shell: GitHub downloads the repo
# of every `uses:` of a job before its first step, so the file is read from that download (decision hang-stop names the
# measured run). claude-settings reads its own checkout.
CI_CHILD_WRAPPER = "os.path.dirname(os.environ['RUNNER_WORKSPACE'])+'/_actions/swlshiv/claude-settings/stable/bin/hang-shell'"
CI_OWN_WRAPPER = "os.environ['GITHUB_WORKSPACE']+'/bin/hang-shell'"
CI_DOWNLOADS = re.compile(r"swlshiv/claude-settings(/[^@\s]+)?@stable")  # a `uses:` that downloads claude-settings at stable
CI_KEY = re.compile(r"""^([ -]*)(["']?)([A-Za-z_][\w-]*)\2[ \t]*:""", re.M)  # a line's key, quoted or with a space before `:`
CI_STEP_CAP = re.compile(r"(?:      - |        )timeout-minutes:")  # a step's own key, in a job's layout


def ci_plain_keys(text):
    """`text` with each line's key written bare as `key:`, so the line readers see a quoted key. The line count stays."""
    return CI_KEY.sub(r"\1\3:", text)


def ci_default_shell(lines, indent):
    """The `defaults.run.shell` value under the `defaults:` key at `indent`, or None. ValueError on a flow or inline form."""
    from workflow_steps import drop_comment
    for key in ("defaults", "run", "shell"):
        at = next((n for n, line in enumerate(lines) if re.match(r"%s%s:" % (indent, key), line)), None)
        if at is None:
            return None
        value = drop_comment(lines[at].split(":", 1)[1].strip())
        if key == "shell":
            return value
        if value:
            raise ValueError("`%s:` is not a block" % key)
        depth = len(lines[at]) - len(lines[at].lstrip())
        lines = list(itertools.takewhile(lambda line: len(line) - len(line.lstrip()) > depth, lines[at + 1:]))
        indent = " +"


def ci_job_steps(block):
    """The raw steps of a job block. ValueError when a `run:` step could be there that this does not read."""
    from all_jobs_passed_rules import job_key
    from workflow_steps import drop_comment, step_value
    found = re.search(r"^    steps:[ \t]*(.*)$", block, re.M)
    if not found:
        if job_key(block, "uses") is None:
            raise ValueError("it has no `steps:` and no `uses:`")
        return []
    if drop_comment(found.group(1).strip()) not in ("", "[]"):
        raise ValueError("`steps:` is not a block list")
    lines = list(itertools.takewhile(lambda line: line.startswith(("     ", "    -")) or not line.strip(),
                                     block[found.end():].split("\n")[1:]))
    text = "\n".join(lines).strip("\n")
    if not text:
        return []
    if not text.startswith("      - ") or any(line.startswith("    -") or line.rstrip() == "      -" for line in lines):
        raise ValueError("a step is at another indent")
    steps = re.split(r"^(?=      - )", text, flags=re.M)[1:]
    if any(all(step_value(step, key) is None for key in ("run", "uses", "wait-all")) for step in steps):
        raise ValueError("a step has no `run:`, `uses:` or `wait-all:` that is read")
    return steps


def ci_shell_fault(value, wrapper):
    """(grade, why) for the effective `shell:` value of a `run:` step, or None when it runs `wrapper`."""
    from workflow_steps import hang_shell_line, wrapper_path
    shell = ci_scalar(value)
    if "${{" in shell:
        return "unknown", "the shell of a `run:` step is an expression"
    if re.fullmatch(r"[|>][0-9+-]*", shell):
        return "unknown", "the shell of a `run:` step is a block scalar"
    line = hang_shell_line(shell)
    if not line:
        return "gap", "a `run:` step's shell is no hang-shell line"
    if wrapper_path(line.group(1)) != ast.unparse(ast.parse(wrapper, mode="eval").body):
        return "gap", "a `run:` step's hang-shell line names another path than %s" % wrapper
    return None


def ci_action_steps(text):
    """The raw steps of an action file, moved to a job's layout. [] for a node or docker action. ValueError when not read."""
    from workflow_steps import drop_comment, without_comments

    def depth(line):
        return len(line) - len(line.lstrip(" "))

    lines = ci_plain_keys(without_comments(text.lstrip("\ufeff"))).split("\n")
    at = next((n for n, line in enumerate(lines) if re.fullmatch(r"runs:[ \t]*", line)), None)
    runs = [] if at is None else list(itertools.takewhile(lambda line: line.startswith(" ") or not line, lines[at + 1:]))
    if not runs:
        raise ValueError("it has no `runs:` block")
    pad = depth(runs[0])
    keys = {line.split(":")[0].strip(): (n, line.split(":", 1)[1]) for n, line in enumerate(runs) if depth(line) == pad and ":" in line}
    using = ci_scalar(keys.get("using", (0, ""))[1])
    if using.startswith("node") or using == "docker":
        return []
    if using != "composite" or "steps" not in keys:
        raise ValueError("its `using:` or `steps:` is not read")
    n, inline = keys["steps"]
    if drop_comment(inline.strip()) not in ("", "[]"):
        raise ValueError("`steps:` is not a block list")
    items = list(itertools.takewhile(lambda line: not line or depth(line) > pad or line.lstrip().startswith("- "), runs[n + 1:]))
    if items and any(line and depth(line) < depth(items[0]) for line in items):
        raise ValueError("a step is at another indent")
    return ci_job_steps("    steps:\n" + "\n".join(" " * 6 + line[depth(items[0]):] for line in items))


def ci_local_actions(root, files, steps, parent, seen):
    """(findings, runs) of the local actions that `steps` use, nested ones too. A finding is (grade, why, action file or None).
    `runs`: one of them has a `run:` step. `seen`: the action folders already read."""
    from workflow_steps import step_value
    found, ran = [], False
    for uses in (ci_scalar(step_value(step, "uses")) for step in steps):
        if not uses.startswith(("./", "$/")):
            continue
        folder = posixpath.normpath(uses[2:] or ".")
        if "${{" in uses:
            found.append(("unknown", "`uses: %s` is an expression" % uses, None))
            continue
        if folder in seen:
            ran = ran or seen[folder]
            continue
        seen[folder] = False
        rel = next((path for path in (posixpath.normpath(posixpath.join(folder, name)) for name in ("action.yml", "action.yaml"))
                    if path in files), None)
        text = None if rel is None else read(root, rel)
        if text is None:
            found.append(("unknown", "`uses: %s` has no tracked action file that can be read" % uses, None))
            continue
        # claude-settings reads its own action's checkout, one `..` for each folder down to it.
        up = "/.." * (0 if folder == "." else len(folder.split("/")))
        wrapper = "os.environ['GITHUB_ACTION_PATH']+'%s/bin/hang-shell'" % up if parent else CI_CHILD_WRAPPER
        try:
            inner = ci_action_steps(text)
            for number, step in enumerate(inner, 1):
                label = "step %s" % (ci_scalar(step_value(step, "name")) or number)
                if step_value(step, "timeout-minutes") is not None:
                    found.append(("gap", "%s: `timeout-minutes` caps its time" % label, rel))
                if step_value(step, "run") is None:
                    continue
                seen[folder] = True
                shell = step_value(step, "shell")
                fault = ("gap", "a `run:` step has no `shell:`") if shell is None else ci_shell_fault(shell, wrapper)
                if fault:
                    found.append((fault[0], "%s: %s" % (label, fault[1]), rel))
                found += ci_run_findings(root, files, step, label, ci_step_folder(step, ""), rel)
            nested, nested_ran = ci_local_actions(root, files, inner, parent, seen)
        except ValueError as err:
            found.append(("unknown", "cannot be read: %s" % err, rel))
            continue
        found += nested
        seen[folder] = seen[folder] or nested_ran
        ran = ran or seen[folder]
    return found, ran


def ci_jobs_text(text):
    """A workflow's text for the line readers: no comment, each key bare, and only jobs below `jobs:`."""
    from workflow_steps import without_comments
    cleaned = ci_plain_keys(without_comments(text.lstrip("\ufeff")))
    parts = re.split(r"^jobs:[ \t]*$\n?", cleaned, maxsplit=1, flags=re.M)
    if len(parts) == 2:  # a top-level key after `jobs:` moves above it
        end = re.search(r"^\S", parts[1], re.M)
        if end:
            cleaned = "%s%s\njobs:\n%s" % (parts[0], parts[1][end.start():], parts[1][:end.start()])
    return cleaned


def ci_env(lines, key):
    """The `env:` map at the first line that `key` (a regex) matches, {name: value as written}. {} with none. None when the map
    is inline, such as a flow map or an expression."""
    for at, line in enumerate(lines):
        found = re.match(r"(%s)env:(.*)$" % key, line)
        if found:
            break
    else:
        return {}
    inline = ci_scalar(found.group(2))
    if inline:
        return {} if inline == "{}" else None
    depth = len(found.group(1))
    under = list(itertools.takewhile(lambda line: not line or len(line) - len(line.lstrip(" ")) > depth, lines[at + 1:]))
    pad = next((len(line) - len(line.lstrip(" ")) for line in under if line), 0)
    pairs = (re.match(r" {%d}([\w-]+):(.*)$" % pad, line) for line in under)
    return {pair.group(1): pair.group(2).strip() for pair in pairs if pair}


def ci_silence_stop(levels):
    """(grade, why) for a checkout step under `levels`, its `env:` maps from the workflow's to the step's, or None when git
    ends a transfer that gets no data: both numbers above 0, as GIT_HTTP_LOW_SPEED_* or as http.lowSpeed* GIT_CONFIG pairs.
    git reads the variable over the pair."""
    env, opaque = {}, False
    for level in levels:
        if level is None:
            env, opaque = {}, True  # what an earlier map set may be replaced
        else:
            env.update(level)

    def value(name):
        text = ci_scalar(env[name])
        if "${{" in text or re.fullmatch(r"[|>][0-9+-]*", text):
            raise ValueError(name)
        return text

    grades = set()
    for variable, option in (("GIT_HTTP_LOW_SPEED_LIMIT", "http.lowspeedlimit"), ("GIT_HTTP_LOW_SPEED_TIME", "http.lowspeedtime")):
        try:
            number = value(variable) if variable in env else None
            if number is None and "GIT_CONFIG_COUNT" in env:
                count = value("GIT_CONFIG_COUNT")
                for n in range(int(count) if count.isdigit() else 0):
                    pair = ("GIT_CONFIG_KEY_%d" % n, "GIT_CONFIG_VALUE_%d" % n)
                    if all(name in env for name in pair) and value(pair[0]).lower() == option:
                        number = value(pair[1])
        except ValueError:
            grades.add("unknown")
            continue
        if number is None and opaque:
            grades.add("unknown")
        elif not (number or "").isdigit() or not int(number):
            grades.add("gap")
    lines = '`GIT_HTTP_LOW_SPEED_LIMIT: "1"` and `GIT_HTTP_LOW_SPEED_TIME: "%d"`' % _nowindow.HANG_SECONDS_DEFAULT
    if "gap" in grades:
        return "gap", "a checkout has no silence stop for git: add %s under `env:`" % lines
    if grades:
        return "unknown", "git's silence stop for a checkout cannot be read; the two lines are %s" % lines
    return None


# A time cap in a command (decision hang-stop). `0` is no cap: `timeout 0` never ends the command.
CI_TIMEOUTS = ("timeout", "gtimeout")
CI_CAP_WORD = re.compile(r"\bg?timeout\b")
CI_NO_CAP = re.compile(r"0*\.?0+[smhd]?")
CI_LOOP_STARTS = ("for", "while", "until")
CI_GLOBAL_FLAG = "--global-timeout"
CI_PLAYWRIGHT_CONFIG = re.compile(r"(^|/)playwright(\.[\w-]+)*\.config\.[cm]?[jt]s$")
CI_GLOBAL_KEY = re.compile(r"\bglobalTimeout[ \t]*:[ \t]*")
CI_SYNTAX_ONLY = re.compile(r"\b(?:ba|da|z)?sh[ \t]+-[a-z]*n[a-z]*[ \t]+[^;&|\n]*")  # `bash -n x.sh` runs nothing of x.sh
CI_NUMBERS = re.compile(r"[\d_.]+(\s*\*\s*[\d_.]+)*")
CI_PROBES = ("nc", "ncat", "netcat", "pg_isready")  # commands that only ask a server whether it answers
CI_PINGS = ("mysqladmin", "redis-cli")  # clients that only ask a server with their `ping` command
CI_FILTERS = ("grep", "egrep", "fgrep", "jq", "head", "tail", "cut", "tr", "wc", "[", "[[", "test")  # only judge an answer
# A quoted text or an escape, else a write of stdout (group 1 is its target); `2>` writes stderr.
CI_STDOUT_TO = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|(?<![\d<>])1?>>?\|?[ \t]*("[^"]*"|'[^']*'|[^\s;&|<>()]+)""")
CI_NOT_KEPT = re.compile(r"""["']?(/dev/(null|stdout|stderr)|\d+|-)["']?""")  # a target that keeps nothing
CI_EXEC_VALUE_FLAGS = WRAPPER_VALUE_FLAGS["docker"] | {"--index"}  # `--index` is compose's own
CI_IDLE = ("sleep", "echo", "printf", "true", ":", "break", "exit", "done")  # what a wait loop does besides asking


def ci_words(part):
    """The words of one simple command, its shell keywords, assignments, case-arm and function heads taken off. None when it
    does not parse."""
    words = segment_tokens(strip_redirections(part))
    if words is None:
        return None
    while words:
        word = words[0]
        if word == "case" and "in" in words:
            words = words[words.index("in") + 1:]
        elif (word in CI_SHELL_WORDS and word not in (*CI_LOOP_STARTS, "done")) or word == "function" or ASSIGNMENT.match(word) or word.endswith("()") \
                or (word.endswith(")") and "(" not in word):
            words = words[1:]
        else:
            break
    return ci_unwrap([GLUED_OPEN.sub("", words[0]), *words[1:]]) if words else words


def ci_is_probe(words, depth=0, kept=False):
    """True when `words` only asks whether a server answers, itself, in a container or in the script it hands to another
    shell. `kept`: its stdout goes to a file or to a command that is no filter."""
    words = ci_unwrap(words)
    at = resolve_command(words)
    if at is None:
        return False
    inner = "" if depth else nested_script(words)
    if inner:
        asked = "/dev/tcp/" in inner
        for _, more, keeps in ci_commands(inner):
            while more and more[0] in (*CI_LOOP_STARTS[1:], "!"):
                more = more[1:]
            if more is None:
                return False
            if not more or more[0] in CI_IDLE or basename(more[0]) in CI_FILTERS:
                continue
            if not ci_is_probe(more, 1, keeps):
                return False
            asked = True
        return asked
    name, rest = basename(words[at]), words[at + 1:]
    if any("/dev/tcp/" in word for word in words):
        return True
    if name in ("docker", "docker-compose", "podman") and "exec" in rest:
        more = rest[rest.index("exec") + 1:]
        while more and more[0].startswith("-"):
            more = more[2 if more[0] in CI_EXEC_VALUE_FLAGS else 1:]
        return bool(more[1:]) and ci_is_probe(more[1:], depth, kept)  # the first word names the container
    if name == "curl":  # a curl that keeps what it reads is a download
        saved = [rest[n + 1:n + 2] for n, word in enumerate(rest) if word == "--output" or re.fullmatch(r"-[A-Za-z]*o", word)]
        glued = [m.group(1) for m in (re.match(r"(?:--output=|-[fsSLkIv]*o)(.+)", word) for word in rest) if m]
        return not kept and all(path == ["/dev/null"] for path in saved + [[path] for path in glued]) \
            and not any(word == "--remote-name" or re.fullmatch(r"-[A-Za-z]*O[A-Za-z]*", word) for word in rest)
    if name == "wget":
        return "--spider" in rest
    return name in CI_PROBES or (name in CI_PINGS and "ping" in rest)


def ci_cap_in(words):
    """The words from `timeout` on when `words` caps the command after it, else None."""
    for at, word in enumerate(words):
        if basename(word) in CI_TIMEOUTS and _walk_wrappers((*words[:at], "x"))[0] == at:
            after, flags = _wrapper_flags("timeout", words, at + 1)
            if any(flag in ("--help", "--version") for flag, _ in flags) or len(words) < after + 2:
                return None
            return None if CI_NO_CAP.fullmatch(words[after]) else words[at:]
    return None


def ci_capped_command(capped):
    """The command after `timeout`, its flags and its number in the words `capped`."""
    after, _ = _wrapper_flags("timeout", capped, 1)
    return capped[after + 1:]


def ci_keeps_stdout(part, piped_to):
    """True when the command `part` writes its stdout to a file, or pipes it into `piped_to`, a command that is no filter."""
    if any(found.group(1) and not CI_NOT_KEPT.fullmatch(found.group(1)) for found in CI_STDOUT_TO.finditer(part)):
        return True
    words = None if piped_to is None else ci_words(piped_to)
    return piped_to is not None and not (words and basename(words[0]) in CI_FILTERS)


def ci_commands(script, unread=None):
    """[(text number, words or None, its stdout is kept)] of each simple command of `script` and of its substitutions, comments and heredoc bodies
    aside. `unread`, a list, gets the text of each command that does not parse."""
    texts, too_deep = _substitutions("\n".join(uncommented(strip_heredoc_bodies(script))), arithmetic=False)
    found = [(0, None)] if too_deep else []
    for number, (text, _) in enumerate(texts):
        ends = []
        segments = split_segments(text, ends)
        for segment, end, after in zip(segments, ends, [*segments[1:], ""]):
            parts = _ampersand_split(CI_FD_AMP.sub("", segment))
            for at, part in enumerate(parts, 1):
                words = ci_words(part)
                if words is None and unread is not None:
                    unread.append(part)
                found.append((number, words, ci_keeps_stdout(part, after if end == "|" and at == len(parts) else None)))
    return found


def ci_tests_or_builds(words, depth=0):
    """True when `words`, or the script they hand to another shell, tests or builds."""
    if ci_hit_heavy(shlex.join(words)):
        return True
    inner = "" if depth else nested_script(words)
    return bool(inner) and any(more and ci_tests_or_builds(more, 1) for _, more, _ in ci_commands(inner))


def ci_command_caps(script, depth=0, unread=None):
    """[(capped words, its stdout is kept)] of the shell `script`, None in place of the words of a command that does not parse.
    A server probe that a loop which sleeps tries again, and an inline loop of probes that sleeps, wait for a server: no cap
    on work."""
    found, loops = [], []  # a loop: [its caps, it sleeps]
    number = 0
    for text, words, kept in ci_commands(script, unread):
        if text != number:
            found += [cap for loop in loops for cap in loop[0]]
            number, loops = text, []
        if words is None:
            found.append((None, False))
            continue
        if words[:1] and words[0] in CI_LOOP_STARTS:
            loops.append([[], False])
        if words[:1] == ["done"]:
            if loops:
                caps, sleeps = loops.pop()
                target = loops[-1][0] if loops else found
                target += [cap for cap in caps if not (sleeps and ci_is_probe(ci_capped_command(cap[0]), kept=cap[1]))]
            continue
        while words and words[0] in CI_LOOP_STARTS[1:]:
            words = words[1:]
        if not words or words[0] == "for":
            continue
        if loops:
            loops[-1][1] = loops[-1][1] or basename(words[0]) == "sleep"
        inner = "" if depth else nested_script(words)
        capped = ci_cap_in(words)
        if capped:
            waits = bool(inner) and re.search(r"\b(until|while)\b", inner) and re.search(r"\bsleep\b", inner)
            if not (waits and ci_is_probe(ci_capped_command(capped))):
                (loops[-1][0] if loops else found).append((capped, kept))
        elif inner:
            (loops[-1][0] if loops else found).extend(ci_command_caps(inner, 1))
    return found + [cap for loop in loops for cap in loop[0]]


def ci_global_flag(script):
    """True when a Playwright command of `script` caps its whole run with CI_GLOBAL_FLAG."""
    for _, words, _ in ci_commands(script):
        if words and any(basename(word) == "playwright" for word in words):
            for at, word in enumerate(words):
                flag, glued, value = word.partition("=")
                if flag == CI_GLOBAL_FLAG and not CI_NO_CAP.fullmatch(value if glued else "".join(words[at + 1:at + 2])):
                    return True
    return False


def ci_shown(words):
    """A capped command as a line shows it: one line, 60 characters at most."""
    return " ".join(" ".join(words).split())[:60]


def ci_run_findings(root, files, step, label, folder, rel):
    """[(grade, why, where)] of the time caps in one `run:` step and in the tracked shell scripts it names, one level down.
    `folder`: the step's working directory, None when it is not one of the tree. `rel`: the file that holds the step."""
    from all_jobs_passed_rules import step_key
    script = ci_script(step)
    if re.search(r"pwsh|powershell|\bcmd\b", step_key(step, "shell") or ""):
        return []
    found = []
    flag = ("gap", "%s: `%s` caps the whole test run; delete the flag and keep `--timeout`, the limit of each test"
            % (label, CI_GLOBAL_FLAG), rel)
    for words, _ in ci_command_caps(script):
        if words is None:
            found.append(("unknown", "%s: a command does not parse as shell" % label, rel))
        else:
            found.append(("gap", "%s: `%s` caps its total time; delete `timeout` and its number: the hang stop ends a hung step"
                          % (label, ci_shown(words)), rel))
    if ci_global_flag(script):
        found.append(flag)
    try:
        runs = CI_SYNTAX_ONLY.sub("true", "\n".join(uncommented(strip_heredoc_bodies(script))))
        called = relative_scripts(runs, files, folder)
    except CannotRun:
        return found + [("unknown", "%s: which scripts it calls cannot be read" % label, rel)]
    for path in dict.fromkeys(called):
        text = read(root, path)
        shell = path.endswith((".sh", ".bash")) or bool(re.match(r"#!.*\b(ba|da|z)?sh\b", text or ""))
        if not shell:
            continue
        if text is None:
            found.append(("unknown", "%s runs %s, which cannot be read as UTF-8" % (label, path), path))
            continue
        unread = []
        caps = ci_command_caps(text, unread=unread)
        # A script holds forms that this line reader does not take apart. One may hide a cap where its text holds the word.
        if any(CI_CAP_WORD.search(part) for part in unread):
            found.append(("unknown", "%s runs %s, where a command does not parse as shell" % (label, path), path))
        for words, _ in caps:
            if words is None:
                continue
            # In a test file, a cap on one case is a hang guard (skill test-practices, P5).
            if TEST_PATH.search(path) and not ci_tests_or_builds(ci_capped_command(words)):
                continue
            found.append(("gap", "%s runs %s, where `%s` caps its total time; delete `timeout` and its number: the hang stop "
                          "ends a hung step" % (label, path, ci_shown(words)), path))
        if ci_global_flag(text):
            found.append(("gap", "%s runs %s, where `%s` caps the whole test run; delete the flag and keep `--timeout`, the "
                          "limit of each test" % (label, path, CI_GLOBAL_FLAG), path))
    return found


def ci_step_folder(step, default):
    """The folder a `run:` step starts in, "" for the root, None when it is not one of the tree."""
    from workflow_steps import step_value
    value = step_value(step, "working-directory")
    return default if value is None else ci_folder(".", ci_scalar(value))


def ci_run_caps(root, files):
    """[(grade, why, where)] of each `globalTimeout` in a tracked Playwright config: a cap on the whole test run."""
    from find_time_pinned import mask_js  # the one-pass JS masker
    found = []
    for rel in sorted(filter(CI_PLAYWRIGHT_CONFIG.search, files)):
        text = read(root, rel)
        if text is None:
            found.append(("unknown", "cannot be read as UTF-8", rel))
            continue
        code = mask_js(text)
        for key in CI_GLOBAL_KEY.finditer(code):
            value = re.match(r"[^,}\n]*", code[key.end():]).group(0).strip()
            if not CI_NUMBERS.fullmatch(value):
                shown = re.match(r"[^,}\n]*", text[key.end():]).group(0).strip()
                found.append(("unknown", "`globalTimeout: %s` is not a number that can be read; delete it" % shown[:40], rel))
            elif all(number.strip("0_. \t") for number in value.split("*")):
                found.append(("gap", "`globalTimeout` caps the whole test run; delete it and keep `timeout`, the limit of each "
                              "test", rel))
    return list(dict.fromkeys(found))


def ci_hang_stop(root, files, rel, text, parent):
    """[(grade, why, where)] of one workflow for the `hang-stop` item, empty when it is in shape. `parent`: it is claude-settings."""
    from workflow_steps import job_block, step_value, workflow_parts
    wrapper = CI_OWN_WRAPPER if parent else CI_CHILD_WRAPPER
    try:
        cleaned = ci_jobs_text(text)
        top, jobs = workflow_parts(cleaned)
        workflow_shell = ci_default_shell(top.split("\n"), "")
        workflow_env = ci_env(top.split("\n"), "")
    except ValueError as err:
        return [("unknown", "cannot be read: %s" % err, rel)]
    found = []
    inside, job, key = False, None, None
    # The raw text, so the line number is the file's.
    for number, line in enumerate(ci_plain_keys(text.lstrip("\ufeff")).split("\n"), 1):
        if re.match(r"[^\s#]", line):
            inside = line.startswith("jobs:")
        elif inside:
            name = re.match(r"  ([\w-]+):", line)
            job = name.group(1) if name else job
            own = re.match(r"    ([A-Za-z_][\w-]*):", line)
            key = own.group(1) if own else None if name else key
            if key == "timeout-minutes" and own or key == "steps" and CI_STEP_CAP.match(line):
                found.append(("gap", "job %s: `timeout-minutes` caps its time" % job, "%s:%d" % (rel, number)))
    for name, _, _ in jobs:
        faults = []
        try:
            block = job_block(cleaned, name) or ""
            steps = ci_job_steps(block)
            runs = [step for step in steps if step_value(step, "run") is not None]
            for step in runs:
                shell = step_value(step, "shell")
                if shell is None:
                    shell = ci_default_shell(block.split("\n"), "    ")
                fault = ci_shell_fault(workflow_shell if shell is None else shell, wrapper)
                if fault:
                    faults.append((*fault, None))
                moved = re.search(r"^ +working-directory:[ \t]*(\S.*?)[ \t]*$", block.split("    steps:")[0], re.M) \
                    or re.search(r"^ +working-directory:[ \t]*(\S.*?)[ \t]*$", top, re.M)
                faults += ci_run_findings(root, files, step, "step %s" % ci_label(step),
                                          ci_step_folder(step, ci_folder(".", ci_scalar(moved.group(1))) if moved else ""), rel)
            for step in steps:
                if not ci_scalar(step_value(step, "uses")).lower().startswith("actions/checkout@"):
                    continue
                fault = ci_silence_stop((workflow_env, ci_env(block.split("\n"), "    "),
                                         ci_env(step.split("\n"), "      - |        ")))
                if fault:
                    faults.append((*fault, None))
            inner, action_runs = ci_local_actions(root, files, steps, parent, {})
            faults += inner
            downloads = any(CI_DOWNLOADS.fullmatch(ci_scalar(step_value(step, "uses"))) for step in steps)
        except ValueError as err:
            faults.append(("unknown", "cannot be read: %s" % err, None))
        else:
            if (runs or action_runs) and not parent and not downloads:
                faults.append(("gap", "no swlshiv/claude-settings action at @stable, so GitHub does not download hang-shell", None))
        found += [(grade, "job %s: %s" % (name, why), where or rel) for grade, why, where in dict.fromkeys(faults)]
    return found


def ci_runs_edited_tests(step, parent):
    """True when `step` runs the test files the pull request edits: the shared action, or in claude-settings its own
    local action or its draft selector."""
    from workflow_steps import step_value
    uses = ci_scalar(step_value(step, "uses"))
    if uses.startswith("%s/%s@" % (SETTINGS_REPO, TOUCHED_TESTS_ACTION)):
        return True
    if not parent:
        return False
    from compile_queue import DRAFT_SELECTOR  # the one home of the selector's path
    return (uses in ("./" + TOUCHED_TESTS_ACTION, "$/" + TOUCHED_TESTS_ACTION)
            or re.search(r"^[ \t]*python3?[ \t]+%s(?![\w.-])" % re.escape("/".join(DRAFT_SELECTOR)), ci_script(step),
                         re.M) is not None)


def ci_no_draft_push(events):
    """(grade, why) when the triggers of a workflow, as ci_triggers reads them, do not show a `synchronize` pull_request
    run, else None."""
    if events is None:
        return "unknown", "`on:` has a shape that is not read"
    if "pull_request" not in events:
        return "gap", "its workflow has no pull_request trigger"
    if events["pull_request"] is not None and "synchronize" not in events["pull_request"]:  # None: the default types
        return "gap", "its pull_request types lack synchronize"
    return None


def ci_profile_fault(step, name):
    """(grade, why) when the `profile:` input of an action step is not the literal `name`, else None. A step with no
    `uses:`, the draft selector's, takes no profile."""
    from workflow_steps import step_value, step_with
    if step_value(step, "uses") is None:
        return None
    inline = step_value(step, "with") or ""
    given = step_with(step).get("profile")
    if inline:  # a flow map, which step_with does not read
        found = re.search(r"""[{,][ \t]*["']?profile["']?[ \t]*:[ \t]*([^,}]*)""", inline)
        if not inline.startswith("{"):
            return "unknown", "the `with:` of its test step is not read"
        given = found.group(1).strip() if found else None
    given = ci_scalar(given)
    if not given:
        return "gap", "its test step has no `profile` input"
    if "${{" in given:
        return "unknown", "the `profile` of its test step is an expression"
    if given != name:
        return "gap", "the `profile` of its test step is %s, not %s" % (given, name)
    return None


def ci_test_job_grade(flow, job, steps, name):
    """(grade, why) of one job whose `steps` run the edited tests: whether a draft push runs one of them on the replay
    profile `name`."""
    fault = ci_no_draft_push(ci_triggers(flow.text))
    if fault:
        return fault
    state = flow.runs(job, "pull_request", True)
    if state is None:
        return "unknown", "its `if:` or a job it needs cannot be read"
    if not state:
        return "gap", "it is skipped on a draft"
    faults = []
    for step in steps:
        answer = flow.step_runs(job, step, "pull_request", True)
        if answer is False:
            faults.append(("gap", "its test step is skipped on a draft"))
            continue
        fault = ci_profile_fault(step, name)
        if answer is None and (fault is None or fault[0] != "gap"):
            fault = "unknown", "the `if:` of its test step cannot be read"
        if fault is None:
            return "pass", "runs on each draft push"
        faults.append(fault)
    return next((fault for fault in faults if fault[0] == "unknown"), faults[0])


def ci_edited_tests(root, files, workflows, parent):
    """(grade, why, where) of the `edited-tests` item: the best job of any tracked workflow."""
    from all_jobs_passed_rules import job_key
    from workflow_steps import job_block, workflow_parts
    where = ".github/workflows"
    path = list(sys.path)
    sys.path.insert(0, os.path.dirname(PICK_CHECK))
    try:
        import pick_check  # the one home of a repository's replay profile
    finally:
        sys.path[:] = path  # the import adds an entry of its own
    try:
        name, parts = pick_check.profile_of(argparse.Namespace(root=root, profile=None, profile_file=None))
    except (pick_check.Unread, ValueError, OSError) as err:
        cause = one_line(err).replace(" (pass --profile or --profile-file)", "")  # flags `ci` does not take
        return "unknown", "no replay profile: %s; add the repo to REPLAY_PROFILES in hooks/mutate_guard.py" % cause, where
    if not any(re.search(part["tests"], rel) for part in parts for rel in files):
        return "n/a", "no file matches the `tests` pattern of profile %s" % name, where
    found, unread = [], []  # (grade, why, file) of each job that runs the tests, and of each thing not read
    calls, holders = [], set()  # (flow, file, job, called file) of each local reusable call; the files with a test job
    for rel in workflows:
        text = read(root, rel)
        if text is None:
            unread.append(("unknown", "cannot be read as UTF-8", rel))
            continue
        try:
            flow = CiWorkflow(ci_jobs_text("\n".join(line.rstrip() for line in uncommented(text.lstrip("\ufeff")))),
                              actions=("synchronize",))  # a later push to a draft
            jobs = workflow_parts(flow.text)[1]
        except ValueError as err:
            unread.append(("unknown", "cannot be read: %s" % err, rel))
            continue
        for job, _, _ in jobs:
            block = job_block(flow.text, job) or ""
            called = job_key(block, "uses") or ""
            if called.startswith(("./", "$/")):
                calls.append((flow, rel, job, posixpath.normpath(called[2:])))
            try:
                steps = [step for step in ci_job_steps(block) if ci_runs_edited_tests(step, parent)]
            except ValueError as err:
                unread.append(("unknown", "job %s cannot be read: %s" % (job, err), rel))
                continue
            if steps:
                holders.add(rel)
                grade, why = ci_test_job_grade(flow, job, steps, name)
                found.append((grade, "job %s: %s" % (job, why), rel))
    while more := {rel for _, rel, _, called in calls if called in holders} - holders:
        holders |= more
    for flow, rel, job, called in calls:
        fault = ci_no_draft_push(ci_triggers(flow.text))
        if called not in holders or (fault and fault[0] == "gap") or flow.runs(job, "pull_request", True) is False:
            continue
        found.append(("unknown", "job %s: calls %s, whose test job is not followed" % (job, called), rel))
    for grade in ("pass", "unknown"):
        best = next((item for item in found if item[0] == grade), None)
        if best:
            return best
    if unread:  # a job that was not read may run them
        return unread[0]
    if found:
        return found[0]
    try:
        if ci_off(root, files):
            return "known gap", "waits for compliance: private repo, no required check", where
    except CannotRun as err:
        return "unknown", str(err), where
    return "gap", "no job runs the test files a pull request edits", where


# The shared checks of claude-settings that a repo calls at @stable, and what in its tree asks for each.
CI_SHARED_CHECKS = (("ste-lint", "Markdown"), ("claude-md-cites", "Markdown"), ("zizmor", "a workflow"),
                    ("code-check", "code"))
CODE_CHECK = os.path.join(os.path.dirname(HERE), "actions", "code-check")


def ci_call_steps(steps):
    """(label, step) of each step that can run. An `if:` is read as CiWorkflow.steps reads it, a folded one unfolded."""
    from workflow_steps import step_value
    for number, step in enumerate(steps, 1):
        if ci_scalar(step_value(step, "if")) in ("false", "${{ false }}"):
            continue
        step = re.sub(r"^((?:      - |        )if:[ \t]*)>[+-]?\d?[ \t]+", r"\1", step, flags=re.M)
        label = ci_scalar(step_value(step, "name")) or str(number)
        yield label, CI_STEP_IF_ON.sub(r"\1" + CI_IF_GOES_ON + r" \2", step)


def ci_action_calls(root, files, workflows):
    """(calls, unread, flows) of the tracked workflows and the local actions they use. A call is (`uses:`, placements,
    chain). `chain`: the (file, label, step) of the workflow step and of each local action's step under it. `placements`:
    each way the job starts, as (flow, file, job) frames from the job that a trigger starts to the job that holds the
    step: a local reusable workflow is linked to the jobs that call it. `unread`: what was not read."""
    from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB, job_key
    from workflow_steps import job_block, step_value, workflow_parts
    flows, unread, jobs, callers, far = {}, [], [], {}, []

    def take(rel, chain, seen):
        for label, step in ci_call_steps(chain[0]):
            here = [*chain[1], (rel, label, step)]
            uses = ci_scalar(step_value(step, "uses"))
            if not uses.startswith(("./", "$/")):
                yield uses, here
                continue
            folder = posixpath.normpath(uses[2:] or ".")
            if folder in seen:
                continue
            path = next((one for one in (posixpath.normpath(posixpath.join(folder, name))
                                         for name in ("action.yml", "action.yaml")) if one in files), None)
            text = read(root, path) if path else None
            try:
                if text is None:
                    raise ValueError("no action file")
                yield from take(path, (ci_action_steps(text), here), seen | {folder})
            except ValueError:
                unread.append(path or folder)

    for rel in workflows:
        text = read(root, rel)
        if text is None:
            unread.append(rel)
            continue
        try:
            cleaned = ci_jobs_text("\n".join(line.rstrip() for line in uncommented(text.lstrip("\ufeff"))))
            flow = CiWorkflow(cleaned)
            for job, _, _ in workflow_parts(cleaned)[1]:
                block = job_block(cleaned, job) or ""
                if (job_key(block, "if") or "") in ("false", "${{ false }}"):
                    continue
                called = job_key(block, "uses") or ""
                if called.startswith(("./", "$/")):
                    callers.setdefault(posixpath.normpath(called[2:]), []).append((rel, job))
                elif called:
                    far.append((rel, job, called))
                for uses, chain in take(rel, (ci_job_steps(block), []), frozenset()):
                    jobs.append((uses, rel, job, chain))
            flows[rel] = flow
        except ValueError:
            unread.append(rel)

    def placements(rel, job, seen):
        here = (flows[rel], rel, job)
        events = ci_triggers(flows[rel].text)
        above = callers.get(rel, [])
        found = [[here]] if not above or events is None or set(events) - {"workflow_call"} else []
        for caller in above:
            if caller not in seen and caller[0] in flows:
                found += [chain + [here] for chain in placements(*caller, seen | {caller})]
        return found or [[here]]

    unread += [called for called in callers if called not in workflows]
    for rel, job, called in far:
        if rel in flows and any(chain[0][2] in chain[0][0].needs(ALL_JOBS_PASSED_JOB)
                                for chain in placements(rel, job, {(rel, job)})
                                if chain[0][0].block(ALL_JOBS_PASSED_JOB) is not None):
            unread.append("%s (job %s calls %s)" % (rel, job, called))
    calls = [(uses, placements(rel, job, {(rel, job)}), chain) for uses, rel, job, chain in jobs if rel in flows]
    return calls, unread, flows


# How the probe judges each input of a shared check, per the list beside the actions. `free`: it narrows nothing.
# ste-lint's `paths` is free: it is read only under `scope: all`, which is itself a gap.
CI_INPUT_LIST = "shared-check-inputs.json"
# The one value that gives code-check its base on each event.
CI_BASE_VALUE = ("${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha || "
                 "github.event.before }}")
CI_INPUT_KINDS = ("free", "needed", "true-only", "changed-only", "default-only", "vendored-only", "covers-default")


def ci_input_rules():
    """{action: {input: kind}} of CI_INPUT_LIST, or None when it cannot be read."""
    try:
        rules = json.loads(read(ACTIONS_DIR, CI_INPUT_LIST) or "")
        if all(kind in CI_INPUT_KINDS for name, _ in CI_SHARED_CHECKS for kind in rules[name].values()):
            return rules
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def ci_left_out(root, files, patterns):
    """The tracked Markdown and app screen files that ste-lint's `exclude` patterns drop and that no SOURCE.txt or
    LICENSE* in their folder, or a parent below the root, marks as copied."""
    from stale_cites import Unknown, glob_regex
    marked = {posixpath.dirname(rel) for rel in files
              if posixpath.basename(rel) == "SOURCE.txt" or posixpath.basename(rel).startswith("LICENSE")} - {""}
    try:
        linted = {rel for rel in files if rel.lower().endswith(".md")} | set(screen_files(root, sorted(files)))
    except Unknown as err:
        raise CannotRun(str(err))
    found = []
    for rel in sorted(linted):
        # run.sh drops a file by the git pathspec, and again by bash `[[ $f == $pattern ]]`, where `*` crosses `/`.
        if not any(glob_regex(p).match(rel) or fnmatch.fnmatchcase(rel, p) for p in patterns):
            continue
        folder = posixpath.dirname(rel)
        while folder and folder not in marked:
            folder = posixpath.dirname(folder)
        if not folder:
            found.append(rel)
    return found


def ci_zizmor_left(files, targets):
    """The tracked files that zizmor audits by default and that `targets` do not cover, or None when the default is not
    read."""
    from check_layout import input_default
    default = input_default(read(ACTIONS_DIR, "zizmor/action.yml") or "", "paths")
    if not default:
        return None
    audited = re.compile(r"workflows/[^/]+\.ya?ml$|(?:^|/)dependabot\.ya?ml$|(?:^|/)action\.ya?ml$")
    covers = [posixpath.normpath(target) for target in targets]
    return [rel for rel in sorted(files) if rel.startswith(default) and audited.search(rel)
            and not any(c == "." or rel == c or rel.startswith(c + "/") for c in covers)]


def ci_input_faults(root, files, rules, step):
    """[(grade, text after `job J, step S`)] for each input of `step` that narrows its shared check."""
    inputs = step_inputs(step)
    if inputs is None:
        return [("unknown", ": its `with:` cannot be read; write each input on its own line as `name: value`")]
    found = []
    for name, kind in sorted(rules.items()):
        if kind == "free" or (name not in inputs and kind != "needed"):
            continue
        written = inputs.get(name, "")
        value = None if written is None else ci_input_value(written)
        if value is None:
            fix = "set it to `%s`" % CI_BASE_VALUE if kind == "needed" else "write it as fixed text or from `github.event`"
            found.append(("unknown", ": input `%s` cannot be read (%s); %s" % (name, one_line(written or "its value"), fix)))
        elif kind == "needed" and not value:
            if written and "${{" in written:
                found.append(("gap", ": `%s` is empty on a pull request (%s); start it with "
                              "`github.event.pull_request.base.sha ||`" % (name, one_line(written))))
            else:
                found.append(("gap", " has no `%s`, so its comment check and scope check skip; add `%s: %s`"
                              % (name, name, CI_BASE_VALUE)))
        elif kind == "true-only" and value != "true":
            found.append(("gap", ": `%s` is %s, so a finding does not fail the step; delete the input"
                          % (name, one_line(written) or "empty")))
        elif kind == "changed-only" and value == "all":
            found.append(("gap", ": `%s` is all on a pull request, so no app screen file is linted and no removed path "
                          "that a file cites is checked; delete the input" % name))
        elif kind == "default-only" and value:
            found.append(("gap", ": `%s` narrows the check; delete the input" % name))
        elif kind == "vendored-only":
            patterns = [p.strip() for p in value.replace(",", "\n").split("\n")]
            try:
                left = ci_left_out(root, files, [p for p in patterns if p and not p.startswith("#")])
            except CannotRun as err:
                found.append(("unknown", ": what `%s` leaves out cannot be told: %s" % (name, err)))
                continue
            if left:
                found.append(("gap", ": `%s` leaves out %s (%d file%s), which has no SOURCE.txt or LICENSE beside it; "
                              "take the pattern out, or name the source of copied text in a SOURCE.txt"
                              % (name, left[0], len(left), "" if len(left) == 1 else "s")))
        elif kind == "covers-default":
            # actions/zizmor/run.sh hands zizmor each word, so a word that starts with `-` is a flag there.
            found += [("gap", ": `%s` passes zizmor the flag `%s`, which can change what fails; delete that word"
                       % (name, word)) for word in value.split() if word.startswith("-")]
            left = ci_zizmor_left(files, [word for word in value.split() if not word.startswith("-")])
            if left is None:
                found.append(("unknown", ": the default of `%s` in actions/zizmor/action.yml cannot be read" % name))
            elif not value.split():
                found.append(("gap", ": `%s` is empty, so there is nothing to audit; delete the input" % name))
            elif left:
                found.append(("gap", ": `%s` leaves out %s; delete the input, or add %s" % (name, left[0], left[0])))
    return found


def ci_queue_skips(flow, job, seen=()):
    """True when the `if:` of `job`, or of a job it needs, skips it on every merge_group run. No output is guessed."""
    from test_windows_split import condition_of
    expr = flow.condition(job)
    if expr is None or job in seen:
        return False
    results = {name: "skipped" if ci_queue_skips(flow, name, (*seen, job)) else "success" for name in flow.ancestors(job)}
    return ci_eval(condition_of(expr or "${{ success() }}"), "merge_group", False, results) is False


def ci_may_skip(flow, job):
    """True when a skip of `job` may leave all-jobs-passed green: its `scope-skips` names the job, or what the rollup
    does with a skip is not read (no step of the shared action, or a `scope-skips` value that is not read)."""
    from all_jobs_passed_rules import (ALL_JOBS_PASSED_JOB, ALL_JOBS_PASSED_USES, REMOTE_ACTION, step_key,
                                       yaml_scalar)
    for step in flow.steps(ALL_JOBS_PASSED_JOB):
        if yaml_scalar(step_key(step, "uses") or "").startswith((REMOTE_ACTION + "@", ALL_JOBS_PASSED_USES)):
            inputs = step_inputs(step)
            value = None if inputs is None else inputs.get("scope-skips", "")
            if value is None:
                return True
            try:
                got = json.loads(value or "{}")
            except ValueError:
                return True
            return not isinstance(got, dict) or bool(got.get(job))
    return True


def ci_wiring_faults(placement, chain, rolled, off):
    """[(grade, text after the action's name, file)] for each reason the call at the end of `chain`, started as
    `placement` says, may not stop a merge. `rolled`: some workflow has an all-jobs-passed job. `off`: CI waits for
    compliance, so no trigger and no `if:` is judged."""
    from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB as rollup
    from workflow_steps import disables, drop_comment, step_value
    (top, top_rel, top_job), (flow, _, job) = placement[0], placement[-1]
    file, label, _ = chain[-1]
    at = "job %s, step %s" % (job, label)
    found = []

    def add(grade, text, where):
        if (grade, text, where) not in found:
            found.append((grade, text, where))

    ignored = [(where, frame.block(name), r"^    continue-on-error:[ \t]*(.*?)[ \t]*$") for frame, where, name in placement]
    ignored = [(where, m.group(1)) for where, block, key in ignored for m in [re.search(key, block, re.M)] if m]
    ignored += [(where, step_value(step, "continue-on-error")) for where, _, step in chain]
    for where, raw in ignored:
        value = None if raw is None else drop_comment(raw).strip()
        if value is None or value in ("false", "False", "FALSE"):
            continue
        if disables("continue-on-error", value):
            add("gap", "%s has `continue-on-error`, so a red check passes; delete that key" % at, where)
        else:
            add("unknown", "%s: whether `continue-on-error` is off cannot be told (%s); delete that key" % (at, value), where)
    if rolled:
        if top.block(rollup) is None:
            add("gap", "%s is in a workflow with no all-jobs-passed job; move the step to a job that all-jobs-passed needs"
                % at, top_rel)
            return found
        if top_job != rollup and top_job not in top.needs(rollup):
            add("gap", "job %s is not in the `needs:` of all-jobs-passed; add %s there" % (top_job, top_job), top_rel)
    if off:
        return found
    events = ci_triggers(top.text)
    if events is None:
        add("unknown", "%s: the `on:` of its workflow cannot be read; write it as a block of events" % at, top_rel)
        return found
    if "pull_request" not in events:
        add("gap", "%s: no pull request starts this workflow; add `pull_request` to its `on:`" % at, top_rel)
        return found

    def test_of(frame, name, hit):
        for one in [name, *frame.ancestors(name)]:
            if hit(one) and frame.condition(one) != "":
                return frame.condition(one) or "it goes on past its line"
        return "of a job it needs"

    def skipped(expr, where, event):
        add("gap", "%s is skipped on %s (if: %s); make the `if:` true there" % (at, event, expr), where)

    def untold(expr, where):
        add("unknown", "%s: whether it runs on a ready pull request cannot be told (if: %s); drop the test" % (at, expr),
            where)

    def on_each_push(frame, ask):
        """ask(flow) for the open and each later push of a ready pull request: False or None when one of them says so."""
        answers = {ask(CiWorkflow(frame.text, (action,), frame.unlabeled)) for action in CI_EVENT_TYPES[:3]}
        return False if False in answers else None if None in answers else True

    for number, (frame, where, name) in enumerate(placement):
        def ready(one):
            return on_each_push(frame, lambda pushed: pushed.runs(one, "pull_request", False))

        state = ready(name)
        expr = None if state else test_of(frame, name, lambda one: ready(one) is state)
        if state is False:
            skipped(expr, where, "a ready pull request")
        # A skipped job that the rollup needs fails it unless ci_may_skip; one in a called workflow does not.
        elif state is None and (number or ci_may_skip(frame, name)):
            untold(expr, where)
    for where, _, step in chain:
        state = on_each_push(flow, lambda pushed: pushed.step_runs(job, step, "pull_request", False))
        if state is False:
            skipped(flow.step_if(job, step, "pull_request", False), where, "a ready pull request")
        elif state is None and not flow.matrix_leg_runs(job, step):
            untold(flow.step_if(job, step, "pull_request", False), where)
    if "merge_group" not in events:
        return found
    for number, (frame, where, name) in enumerate(placement):
        # A skip that turns the rollup red is what queue-ready reports.
        if (number or ci_may_skip(frame, name)) and ci_queue_skips(frame, name):
            skipped(test_of(frame, name, lambda one: ci_queue_skips(frame, one)), where, "merge_group")
    for where, _, step in chain:
        expr = flow.step_if(job, step, "merge_group", False)
        results = dict.fromkeys(flow.ancestors(job), "success")
        if flow.never_queued(step) or (expr is not None and ci_eval(expr, "merge_group", False, results) is False):
            skipped(expr, where, "merge_group")
    return found


def ci_has_code(root, files):
    """True when a tracked file has a language of the code-check action's table."""
    path = list(sys.path)
    sys.path.insert(0, CODE_CHECK)
    try:
        import code_check  # the one home of which file is code
    finally:
        sys.path[:] = path
    try:
        std = code_check.load_standard()
        here = [rel for rel in files if os.path.isfile(os.path.join(root, *rel.split("/")))]
        return bool(code_check.classify(root, here, std)[0])
    except (OSError, ValueError, KeyError) as err:
        raise CannotRun("code cannot be told from other files: %s" % one_line(err))


def ci_shared_checks(root, files, workflows, parent):
    """[(grade, why, file)] of the `shared-checks` item."""
    from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB as rollup
    everywhere = ".github/workflows"
    if parent:
        return [("n/a", "claude-settings holds the shared checks", everywhere)]
    try:
        asked = {"Markdown": any(rel.lower().endswith(".md") for rel in files), "a workflow": True,
                 "code": ci_has_code(root, files)}
    except CannotRun as err:
        return [("unknown", str(err), everywhere)]
    rules = ci_input_rules()
    if rules is None:
        return [("unknown", "the list of shared check inputs cannot be read", "actions/%s" % CI_INPUT_LIST)]
    calls, unread, flows = ci_action_calls(root, files, workflows)
    used = {uses for uses, _, _ in calls}
    rolled = any(flow.block(rollup) is not None for flow in flows.values())
    off, unsure = False, None
    try:
        off = ci_off(root, files)
    except CannotRun as err:
        unsure = str(err)
    found, called = [], False
    for name, shape in CI_SHARED_CHECKS:
        action = "%s/actions/%s@stable" % (SETTINGS_REPO, name)
        if not asked[shape]:
            continue
        if action not in used:
            pinned = sorted(use.rsplit("@", 1)[1] for use in used if use.startswith(action.rsplit("@", 1)[0] + "@"))
            if unread:
                why = "%s is not seen, and %s cannot be read" % (action, cut_list.joined(unread, 3))
                found.append(("unknown", why, everywhere))
            elif pinned:
                why = "%s is pinned at %s, not @stable" % (action.rsplit("@", 1)[0], ", ".join(pinned))
                found.append(("gap", why, everywhere))
            else:
                found.append(("gap", "no step calls %s, asked of a repo with %s" % (action, shape), everywhere))
            continue
        called = True
        if unsure:
            continue
        ways = []
        for uses, placements, chain in calls:
            if uses != action:
                continue
            file, label, step = chain[-1]
            inputs = [(grade, "job %s, step %s%s" % (placements[0][-1][2], label, text), file)
                      for grade, text in ci_input_faults(root, files, rules[name], step)]
            ways += [ci_wiring_faults(placement, chain, rolled, off) + inputs for placement in placements]
        best = min(ways, key=lambda faults: (sum(fault[0] == "gap" for fault in faults), len(faults)))
        found += [(grade, "%s: %s" % (action, text), file) for grade, text, file in best]
    if called and unsure:
        found.append(("unknown", unsure, everywhere))
    elif called and not rolled:
        found.append(("unknown", "no workflow has an all-jobs-passed job, so whether a red shared check stops a merge "
                                 "cannot be told", everywhere))
    if found:
        return found
    each = "each shared check that this repo's files ask for is called with no narrowing input, in a job that " \
           "all-jobs-passed needs"
    return [("pass", each + ("; no pull request starts it yet (item pull-request)" if off else ""), everywhere)]


def ci_rollup(rel, text, parent):
    """[(grade, why)] of the `rollup` item of one workflow that holds all-jobs-passed, from its raw text."""
    if parent:
        return [("n/a", "lint/check_all_jobs_passed.py checks claude-settings' own rollup (%s)" % rel)]
    from all_jobs_passed_rules import (ALL_JOBS_PASSED_JOB, UNREAD_WITH, child_action_steps, child_problems, child_unread,
                                       job_block)
    text = text.replace("\r\n", "\n")
    unread, blind = child_unread(text), ci_triggers("\n".join(uncommented(text))) is None
    found = []
    for problem in child_problems(text):
        if problem == UNREAD_WITH:
            found.append(("unknown", "%s; write each key and value of with: in a plain form" % problem))
        elif problem in unread:
            found.append(("unknown", "%s; add the job to needs:, or write its if: in a form that the rules read" % problem))
        elif blind:
            found.append(("unknown", "%s; the on: of this file cannot be read" % problem))
        else:
            found.append(("gap", "%s; the form is in actions/all-jobs-passed/action.yml of claude-settings" % problem))
    steps = child_action_steps(job_block(text, ALL_JOBS_PASSED_JOB))
    inputs = step_inputs(steps[0][1]) if len(steps) == 1 else None
    workflow = None if inputs is None else inputs.get("workflow", "")
    if workflow in ("", "~", "null"):
        found.append(("gap", "the all-jobs-passed step sets no workflow:, so this repo's CI does not check its needs: on a "
                             "change; add workflow: %s under with:, and before it an actions/checkout step with "
                             "persist-credentials: false" % rel))
    elif inputs is not None and workflow is None:
        found.append(("unknown", "%s; write each key and value of with: in a plain form" % UNREAD_WITH))
    if not found:
        found = [("pass", "each job that runs on a ready pull request is in needs:, and this repo's CI checks that on each run")]
    return [(grade, "%s (%s)" % (why, rel)) for grade, why in found]


# The `ci` items `action-pins`, `checkout-creds`, `pipe-exit` and `fetch-depth`: audit items 8, 9, 14 and 16 of skill
# ci-hygiene, read from every tracked workflow and action file.
CI_AUDIT_PASSES = (
    ("action-pins", "each uses: is a full commit SHA, this repo's own action, or a claude-settings action at @stable"),
    ("checkout-creds", "each actions/checkout sets persist-credentials: false"),
    ("pipe-exit", "no check loses its exit code to tail or head"),
    ("fetch-depth", "each full-history checkout has a comment about its reader; a person judges whether it is the true one"),
)
CI_ACTION_FILE = re.compile(r"(?:^|/)action\.ya?ml$")
CI_USES_LINE = re.compile(r"""^[ -]*["']?uses["']?[ \t]*:""")
CI_LINE_MARK = re.compile(r" #@(\d+)$")  # the file's line number, put on each `uses:` line before the line readers
CI_PINNED = re.compile(r"\$/.*|[\w.-]+/[\w.-]+(/[^@\s]+)?@[0-9a-fA-F]{40}|docker://[^@\s]+@sha256:[0-9a-f]{64}")
CI_ZIZMOR_SELF = re.compile(r"#\s*zizmor:\s*ignore\[[^]]*\bself-repository\b")
CI_CUT_PIPE = re.compile(r"\|&?(?:\s|\\\n)*(?:[\w/.-]*/)?(?:tail|head)\b")
CI_SHELL_SCRIPT = re.compile(r"#!.*\b(?:ba|da|z)?sh\b")
CI_SOURCE = re.compile(r"(?:^|[\s({;])(?:source|\.)[ \t]")  # a text that may read a script into this shell
CI_BLOCK_VALUE = re.compile(r"\s*[|>][0-9+-]*(?:\s+#.*)?")
CI_WRAPPER_VALUES = frozenset(("--spec", "--from", "--package", "-p", "-u"))  # options of a wrapper that take a value
CI_SYNTAX_RUN = re.compile(r"\b(?:ba)?sh +-n\b[^;&|\n]*")  # `bash -n x.sh` reads the script and runs none of it
CI_JOB_LINE = re.compile(r"""^  ["']?[\w-]+["']?:""")
# The words that a comment on a full-history checkout may hold. Near the step it may also name a commit or a base.
CI_HISTORY_FAR = re.compile(r"depth|histor|diff|merge[ -]base|git log", re.I)
CI_HISTORY_NEAR = re.compile(CI_HISTORY_FAR.pattern + "|base|commit|ancestr", re.I)


def ci_marked(text):
    return "\n".join("%s #@%d" % (line, number) if CI_USES_LINE.match(line) else line
                     for number, line in enumerate(text.lstrip("\ufeff").split("\n"), 1))


def ci_pipe_shell(value):
    """(False when the `shell:` value is no POSIX shell, True when it starts with pipefail on). None: no `shell:`."""
    from workflow_steps import hang_shell_line
    shell = "" if value is None else ci_scalar(value)
    wrapped = hang_shell_line(shell)
    word = (wrapped.group(2) or "") if wrapped else shell
    if word and not re.match(r"(?:\S*/)?(?:ba)?sh\b", word):
        return False, False
    return True, word == "bash" or bool(re.search(r"-\w*o +pipefail\b", word))


def ci_default_folder(*blocks):
    """The `working-directory` of the first of `blocks` (a job, then the workflow) that sets a default one, "" for none."""
    for block in blocks:
        found = re.search(r"^ +working-directory:[ \t]*(\S.*?)[ \t]*$", block.split("    steps:")[0], re.M)
        if found:
            return ci_folder(".", ci_scalar(found.group(1)))
    return ""


def ci_every_step(root, files, workflows):
    """(steps, unread). A step is (file, line of its `uses:` or 0, job or None, raw step or None, `shell:` value, default
    folder, `uses:` of a job-level call or None) of each tracked workflow and action file. `unread` is (why, file)."""
    from workflow_steps import job_block, step_value, workflow_parts
    steps, unread = [], []

    def mark(value):
        found = CI_LINE_MARK.search(value or "")
        return int(found.group(1)) if found else 0

    for rel in sorted(set(workflows) | {rel for rel in files if CI_ACTION_FILE.search(rel)}):
        text = read(root, rel)
        if text is None:
            unread.append(("it is not UTF-8 text", rel))
            continue
        try:
            if rel not in workflows:
                for step in ci_action_steps(ci_marked(text)):
                    steps.append((rel, mark(step_value(step, "uses")), None, step, step_value(step, "shell"), "", None))
                continue
            cleaned = ci_jobs_text(ci_marked(text))
            top, jobs = workflow_parts(cleaned)
            shell = ci_default_shell(top.split("\n"), "")
        except ValueError as err:
            unread.append((str(err), rel))
            continue
        for job, _, _ in jobs:
            block = job_block(cleaned, job) or ""
            try:
                found = ci_job_steps(block)
                own = ci_default_shell(block.split("\n"), "    ")
                folder = ci_default_folder(block, top)
                call = re.search(r"^    uses:[ \t]*(.*?)[ \t]*$", block, re.M)
                if call:
                    steps.append((rel, mark(call.group(1)), job, None, None, "", call.group(1)))
                for step in found:
                    value = step_value(step, "shell")
                    value = value if value is not None else own if own is not None else shell
                    steps.append((rel, mark(step_value(step, "uses")), job, step, value, folder, None))
            except ValueError as err:
                unread.append(("job %s: %s" % (job, err), rel))
    return steps, unread


def ci_where(job, step):
    if step is None:
        return "job %s" % job
    label = "step %s" % ci_label(step)
    return label if job is None else "job %s, %s" % (job, label)


def ci_action_pins(where, value, raw_line):
    """(grade, why) of one `uses:` value, or None when it is pinned as item 8 asks."""
    try:
        ref = ci_scalar(value)
    except ValueError:
        return "unknown", "cannot be read: %s: its `uses:` value" % where
    if CI_PINNED.fullmatch(ref) and not ref.lower().startswith(SETTINGS_REPO.lower()) or CI_DOWNLOADS.fullmatch(ref):
        return None
    if ref.startswith("./"):
        if CI_ZIZMOR_SELF.search(raw_line):
            return None
        return "gap", ("%s uses %s; call this repo's own action as $/<path>, or mark the line "
                       "# zizmor: ignore[self-repository]" % (where, ref))
    if ref.lower().startswith(SETTINGS_REPO.lower()):
        return "gap", "%s uses %s; call a claude-settings action at the literal @stable" % (where, ref)
    if ref.startswith("docker://"):
        return "gap", "%s uses %s; pin the image by its digest: docker://<image>@sha256:<digest>" % (where, ref)
    return "gap", ("%s uses %s, which is no full commit SHA; pin it as %s@<40-character SHA> # <version>"
                   % (where, ref, ref.split("@")[0]))


def ci_checkout_creds(where, inputs):
    """(grade, why) of one actions/checkout step with the inputs `inputs` (step_inputs), or None when it keeps no token."""
    value = None if inputs is None else inputs.get("persist-credentials", "")
    if value is None or "${{" in value:
        return "unknown", "%s: persist-credentials cannot be read; write persist-credentials: false" % where
    if value.lower() == "false":
        return None
    return "gap", ("%s: actions/checkout leaves the token in the checkout; add persist-credentials: false under its with:"
                   % where)


def ci_comments(lines):
    """The comment of each line of a YAML file, "" for none. A line of a block scalar is content, so it has none."""
    from workflow_steps import BLOCK_HEADER
    found, column = [], None
    for line in lines:
        if column is not None and (not line.strip() or len(line) - len(line.lstrip(" ")) > column):
            found.append("")
            continue
        column = None
        if line.lstrip().startswith("#"):
            found.append(line.strip())
            continue
        found.append(line[len((uncommented(line) or [""])[0]):])
        if BLOCK_HEADER.search(line):
            column = len(re.match(r"[ -]*", line).group(0))
    return found


def ci_history_comment(text, number, in_job, alone):
    """True when a comment in reach of the checkout whose `uses:` is line `number` speaks of its reader. `alone`: the file
    has one full-history checkout, so a comment at its head counts."""
    lines = text.lstrip("\ufeff").split("\n")
    comments = ci_comments(lines)

    def bare(at):  # a line that holds only a comment
        return lines[at].lstrip().startswith("#") and bool(comments[at])

    def above(at):
        found = []
        while at > 0 and bare(at - 1):
            at -= 1
            found.append(comments[at])
        return found

    start = number - 1
    if not lines[start].lstrip().startswith("- "):
        dash = len(lines[start]) - len(lines[start].lstrip(" ")) - 2
        while start > 0 and not lines[start].startswith(" " * dash + "- "):
            start -= 1
    dash = len(lines[start]) - len(lines[start].lstrip(" "))
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or bare(end) or len(lines[end]) - len(lines[end].lstrip(" ")) > dash):
        end += 1
    while bare(end - 1) and len(lines[end - 1]) - len(lines[end - 1].lstrip(" ")) <= dash or not lines[end - 1].strip():
        end -= 1
    if any(CI_HISTORY_NEAR.search(comment) for comment in comments[start:end] + above(start)):
        return True
    far = []
    if in_job:
        job = next((at for at in range(start, -1, -1) if CI_JOB_LINE.match(lines[at])), None)
        if job is not None:
            far += above(job) + comments[job:start]
    if alone:
        far += itertools.takewhile(bool, (comments[at] if bare(at) else "#" if not lines[at].strip() else ""
                                          for at in range(len(lines))))
    return any(CI_HISTORY_FAR.search(comment) for comment in far)


def ci_called_scripts(runs, files, folder, action):
    """The tracked files that the shell text `runs` calls by a path, from `folder`. `action`: the folder of the action
    file that holds the text, None in a workflow. CannotRun when the calls cannot be read."""
    text = CI_SYNTAX_RUN.sub("true", "\n".join(uncommented(strip_heredoc_bodies(runs))))
    places = [(r"\$\{GITHUB_WORKSPACE\}|\$GITHUB_WORKSPACE\b|\$\{\{\s*github\.workspace\s*\}\}", "")]
    if action is not None:
        places.append((r"\$\{GITHUB_ACTION_PATH\}|\$GITHUB_ACTION_PATH\b|\$\{\{\s*github\.action_path\s*\}\}", action))
    if folder is None:
        if any(script and not script.startswith(ANCHORED) for _, script, _, _ in script_runs(text)):
            raise CannotRun("the working directory is no folder of the tree")
        return []
    for pattern, place in places:
        to = posixpath.relpath(place or ".", folder or ".")
        text = re.sub(pattern, lambda _: to, text)
    return list(dict.fromkeys(relative_scripts("cd %s\n%s" % (shlex.quote(folder or "."), text), files)))


def ci_cut_pipes(script, pipefail, called, sourced=None):
    """(command, `tail` or `head`) of each check in the shell `script` whose exit code that pipe loses, and (None, None)
    for a text that does not parse. `pipefail`: it is on when the script starts. `called(part)`: the command runs a
    script of the repo. `sourced(part, on)` hears each `source` or `.` command and the pipefail state it runs under.
    The commands of a `{ }` group or a loop that feeds a pipe are judged as its first stage."""
    texts, too_deep = _substitutions(strip_heredoc_bodies(script), arithmetic=False, numbered=0)
    found = [(None, None)] if too_deep else []

    def words_of(part):  # read only where it can matter: a long script holds thousands of commands
        words = segment_tokens(strip_redirections(part))
        while words and (words[0] in CI_SHELL_WORDS or ASSIGNMENT.match(words[0])):
            words = words[1:]
        return words and [GLUED_OPEN.sub("", words[0]), *words[1:]]

    def walk(number, on, captured):
        ends = []
        segments = split_segments(texts[number][0], ends)
        stages = []  # the commands of the pipeline so far
        groups = {}  # stage number -> the commands of the group or loop that the stage closes
        history, opens = [], []
        for at, (segment, end) in enumerate(zip(segments, ends)):
            part = segment.lstrip("& \t") if stages else segment
            if not on and CI_CUT_PIPE.search(part) and words_of(part) is None:
                found.append((None, None))
            if "pipefail" in part:
                words = words_of(part)
                if words and words[0] == "set":
                    for flag, value in zip(words[1:], words[2:]):
                        if value == "pipefail" and flag[:1] in "-+" and "o" in flag[1:]:
                            on = flag[0] == "-"
            if "\x02" in segment:
                for child in SUBSTITUTION_PLACE_RE.findall(segment):
                    walk(int(child), on, True)
            if sourced and CI_SOURCE.search(part):
                words = words_of(part)
                if words and words[0] in ("source", "."):
                    sourced(part, on)
            if part.strip():
                tokens = part.split()
                lead = list(itertools.takewhile((CI_SHELL_WORDS - {"}", "done"} | {"for"}).__contains__, tokens))
                head = tokens[len(lead)] if len(lead) < len(tokens) else ""
                if head.rstrip(");") in ("}", "done") and opens:
                    groups[len(stages)] = history[opens.pop():]
                opens += [len(history)] * sum(token in ("{", "for", "while", "until") for token in lead)
                if tokens[-1] == "{" and len(lead) < len(tokens):  # `name() {`
                    opens.append(len(history))
                history.append(part)
                stages.append(part)
            if end == "|" or end == "\n" and not part.strip():
                continue
            if not on and any("tail" in stage or "head" in stage for stage in stages[1:]):
                commands = [words_of(stage) for stage in stages]
                cut = next((n for n, words in enumerate(commands)
                            if n and words and basename(words[0]) in ("tail", "head")), None)
                after = itertools.islice((segments[n] for n in range(at + 1, len(segments)) if segments[n].strip()), 2)
                if cut is not None and not any("PIPESTATUS" in later for later in after):
                    kept = captured or any(CI_PASSES_ON.search(stage) for stage in stages)
                    for member in (member for n in range(cut) for member in groups.get(n, [stages[n]])):
                        words = words_of(member)
                        if words and ci_pipe_check(member, words, called, kept):
                            shown = SUBSTITUTION_PLACE_RE.sub("$(...)", member).strip().split("\n")[0][:60]
                            found.append((shown, basename(commands[cut][0])))
                            break
            stages, groups = [], {}

    if texts:
        walk(len(texts) - 1, pipefail, False)
    return found


def ci_pipe_check(part, words, called, kept):
    """True when the command `words` is a check: its exit code says that something is wrong. `kept`: its output is
    captured or sent to a file, so a script of the repo is then a read."""
    if {"--version", "-V", "--help"} & set(words):
        return False
    if called(part):
        return not kept
    wrapped = False
    while words and (words[:2] == ["pipx", "run"] or basename(words[0]) in ("npx", "uvx", "sudo")):
        words = words[2 if basename(words[0]) == "pipx" else 1:]
        while words and words[0].startswith("-"):
            words = words[2 if words[0] in CI_WRAPPER_VALUES else 1:]
        wrapped = True
    if not words or ci_install(words):
        return False
    if wrapped:  # `zizmor==1.2.3` and `eslint@9` name the command before the version
        words = [re.sub(r"(?<=.)(?:==|@)[^/]*$", "", words[0]), *words[1:]]
        part = shlex.join(words)
    command = basename(words[0])
    if "-showdestinations" in words or command == "make" and {"-v", "-n"} & set(words):
        return False
    return (command in CI_LIGHT_LINTERS | {"zizmor", "make"} or words[:2] in (["npm", "run"], ["pnpm", "run"])
            or ci_hit_heavy(part))


def ci_pipe_exit(where, step, shell, folder, action, files, reader):
    """[(grade, why)] of one `run:` step and of the shell scripts it calls, one level down."""
    from workflow_steps import step_value
    script = ci_script(step)
    if shell is not None and CI_BLOCK_VALUE.fullmatch(shell) and CI_CUT_PIPE.search(script):
        return [("unknown", "%s: its shell: is a block scalar, which is not read; write it on one line" % where)]
    posix, pipefail = ci_pipe_shell(shell)
    if not posix:
        return []
    if step_value(step, "working-directory") is not None:
        folder = ci_folder(".", ci_scalar(step_value(step, "working-directory")))
    found = []
    inherited = collections.defaultdict(list)  # script -> the pipefail state of each `source` of it in the step

    def judge_text(text, on, start, lead, note=None):
        cuts = CI_CUT_PIPE.search(text)
        if not cuts and not (note is not None and CI_SOURCE.search(text)):
            return

        def paths_of(part):
            try:
                return ci_called_scripts(part, files, start, action)
            except CannotRun:
                return []

        def sourced(part, state):
            for path in paths_of(part):
                note[path].append(state)

        hear = None if note is None else sourced
        for command, into in ci_cut_pipes(text, on, lambda part: bool(paths_of(part)), hear):
            if not cuts:
                break
            if command is None:
                found.append(("unknown", "%s: a command piped into tail or head does not parse as shell; put "
                              "set -o pipefail above it" % lead))
            else:
                found.append(("gap", "%s%s is piped into %s, so its failure is lost; put set -o pipefail above it"
                              % (lead + (", where " if " runs " in lead else ": "), command, into)))

    judge_text(script, pipefail, folder, where, inherited)
    try:
        paths = ci_called_scripts(script, files, folder, action)
    except CannotRun:
        if not any(posixpath.basename(rel) in script for rel in files):  # no call by a path can name a file of the tree
            return found
        return found + [("unknown", "%s: which scripts it calls cannot be read; write each call as a plain path" % where)]
    for path in paths:
        text = reader(path)
        if not (path.endswith((".sh", ".bash")) or CI_SHELL_SCRIPT.match(text or "")):
            continue
        if text is None:
            found.append(("unknown", "%s cannot be read as UTF-8" % path))
        else:
            # A sourced script keeps the step's pipefail. Any other mention of its name may be a call that does not.
            states = inherited.get(path, [])
            named = "\n".join(uncommented(script)).count(posixpath.basename(path))
            judge_text(text, bool(states) and all(states) and len(states) == named, folder, "%s runs %s" % (where, path))
    return found


def ci_audit_items(root, files, workflows):
    """[(item, grade, why, where)] of the four items; an item with no finding passes."""
    from workflow_steps import step_value
    steps, unread = ci_every_step(root, files, workflows)
    reader = functools.lru_cache(maxsize=None)(lambda rel: read(root, rel))  # each file is read once
    found = [(item, "unknown", "cannot be read: %s" % why, rel) for why, rel in unread for item, _ in CI_AUDIT_PASSES]
    full = []  # (file, line, job) of each full-history checkout
    for rel, line, job, step, shell, folder, call in steps:
        where = ci_where(job, step)
        value = call if step is None else step_value(step, "uses")
        at = "%s:%d" % (rel, line)
        if value is not None:
            pin = ci_action_pins(where, value, reader(rel).lstrip("\ufeff").split("\n")[line - 1])
            if pin:
                found.append(("action-pins", *pin, at))
        if step is None:
            continue
        try:
            checkout = ci_scalar(value).lower().startswith("actions/checkout@")
        except ValueError:
            checkout = False
        if checkout:
            inputs = step_inputs(step)
            creds = ci_checkout_creds(where, inputs)
            if creds:
                found.append(("checkout-creds", *creds, at))
            depth = None if inputs is None else inputs.get("fetch-depth", "1")
            if depth is None:
                found.append(("fetch-depth", "unknown", "cannot be read: %s: its fetch-depth" % where, at))
            elif not re.fullmatch(r"0*[1-9]\d*", depth):
                full.append((rel, line, job, where))
        if step_value(step, "run") is not None:
            action = None if rel in workflows else posixpath.dirname(rel)
            found += [("pipe-exit", grade, why, rel)
                      for grade, why in ci_pipe_exit(where, step, shell, folder, action, files, reader)]
    count = collections.Counter(rel for rel, _, _, _ in full)
    for rel, line, job, where in full:
        if not ci_history_comment(reader(rel), line, job is not None, count[rel] == 1):
            why = ("%s fetches the full history and no comment names its reader; add above the checkout: # Full history: "
                   "<the CI step> reads <what>. With no such reader, delete fetch-depth" % where)
            found.append(("fetch-depth", "gap", why, "%s:%d" % (rel, line)))
    for item, fine in CI_AUDIT_PASSES:
        if not any(one[0] == item for one in found):
            found.append((item, "pass", fine, ""))
    order = [item for item, _ in CI_AUDIT_PASSES]
    return sorted(dict.fromkeys(found), key=lambda one: order.index(one[0]))


def probe_ci(root):
    from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB as rollup
    files = set(tracked(root))
    workflows = sorted(rel for rel in files if WORKFLOW.match(rel))
    if not workflows:
        return finish("ci", [], "n/a - no tracked workflow", 0)
    lines, grades, hang, clash, rolled = [], set(), [], [], False
    parent = is_settings(root, live_anchors())
    for rel in workflows:
        text = read(root, rel)
        if text is None:
            hang.append(("unknown", "cannot be read as UTF-8", rel))
            continue
        hang += ci_hang_stop(root, files, rel, text, parent)
        flow = CiWorkflow("\n".join(uncommented(text)))
        clash += ci_group_clash(rel, flow.text)
        if flow.block(rollup) is not None:
            found, seen = ci_items(root, files, rel, flow)
            rolled = True
            lines += found
            grades |= seen
            for grade, why in ci_rollup(rel, text, parent):
                lines.append("  rollup: %s - %s" % (grade, why))
                if grade != "n/a":
                    grades.add(grade)
    if not rolled:
        lines.append("  rollup: unknown - no tracked workflow has an %s job" % rollup)
        grades.add("unknown")
    edited = ci_edited_tests(root, files, workflows, parent)
    lines.append("  edited-tests: %s - %s (%s)" % edited)
    if edited[0] != "n/a":
        grades.add(edited[0])
    for grade, why, where in ci_shared_checks(root, files, workflows, parent):
        lines.append("  shared-checks: %s - %s (%s)" % (grade, why, where))
        if grade != "n/a":
            grades.add(grade)
    for item, grade, why, where in ci_audit_items(root, files, workflows):
        lines.append("  %s: %s - %s%s" % (item, grade, why, " (%s)" % where if where else ""))
        grades.add(grade)
    lines += ["  group-clash: %s - %s (%s)" % item for item in clash]
    grades |= {grade for grade, _, _ in clash}
    if not clash:
        lines.append("  group-clash: pass - no job's concurrency group is its workflow's group")
    hang += ci_run_caps(root, files)
    lines += ["  hang-stop: %s - %s (%s)" % item for item in hang]
    grades |= {grade for grade, _, _ in hang}
    if not hang:
        lines.append("  hang-stop: pass - each `run:` step runs under hang-shell, each checkout has a silence stop for git, "
                     "and no job, step or command caps its time")
    if "gap" in grades:
        return finish("ci", lines, "out", 1)
    if "unknown" in grades:
        return finish("ci", lines, "unknown", 2)
    return finish("ci", lines, "in shape", 0)


def probe_fixed_wait(root):
    import find_time_pinned as finder  # the one home of which files are read and what is a fixed wait
    seen, scan = [], finder.scan_file

    def counted(top, rel, kind):
        seen.append(rel)
        return scan(top, rel, kind)

    # The finder's report does not say whether it read any file, which is what tells n/a from in shape.
    finder.scan_file = counted
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            finder.main([root, "--check", "--json"])
    finally:
        finder.scan_file = scan
    try:
        found = json.loads(out.getvalue())
    except ValueError:
        raise CannotRun("find_time_pinned.py: %s" % one_line(out.getvalue()))
    waits = {}  # path -> the findings that the group grades
    graded = finder.CHECK_FAILS + (finder.UI_WAIT, "wait-cap")
    for finding in found["findings"]:
        if finding["category"] in graded and (finding["category"] != "wait-cap" or finding.get("own_bound")):
            waits.setdefault(finding["path"], []).append(finding)
    lines = []
    for rel, hits in sorted(waits.items()):
        kinds = [hit["category"] for hit in hits]
        counts = ", ".join("%s %d" % (name, kinds.count(name)) for name in graded if name in kinds)
        lines.append("  %s: gap - %s, first at line %d (find_time_pinned.py)"
                     % (rel, counts, min(hit["line"] for hit in hits)))
    unread = [entry["path"] for entry in found["unread"]]
    lines += unread_lines(unread)
    if waits:
        return finish("fixed-wait", lines, "out - %d file(s) with a fixed wait" % len(waits), 1)
    if unread:
        return finish("fixed-wait", lines, "unknown - %d file(s) cannot be read" % len(unread), 2)
    if not seen:
        return finish("fixed-wait", lines, "n/a - no file the finder reads", 0)
    return finish("fixed-wait", lines, "in shape - %d file(s) read" % len(seen), 0)


def pick_line_kinds():
    """pick_check.LINE_KINDS, read beside this file: a case may point PICK_CHECK at a stub."""
    folder = os.path.join(os.path.dirname(HERE), "skills", "ci-hygiene")
    sys.path.insert(0, folder)
    try:
        from pick_check import LINE_KINDS  # lazy: it loads the replay profiles
    finally:
        sys.path.remove(folder)
    return LINE_KINDS


# The files of the child's shared exception row, which a strict run asks the test-pick probe about, each
# mapped to pick_check's answer (`213/319 wide`, `no rule`, `gone`), or None while unread. Empty outside strict and with no row.
PICK_ALSO = {}
# The pick_check flag of a strict run, which judges each code file that HEAD holds. Empty outside strict.
PICK_EVERY = []


def probe_test_pick(root):
    argv = [sys.executable, PICK_CHECK, "--root", root] + ["--also=" + path for path in PICK_ALSO] + PICK_EVERY
    try:
        code, output, hung = _nowindow.run_until_hang(argv, stdin=subprocess.DEVNULL)
    except OSError as err:
        raise CannotRun("pick_check.py: %s" % err)
    if hung:
        raise CannotRun("pick_check.py hung")
    found = {}  # the kind of a report line -> the rest of each such line
    for line in output.splitlines():
        kind, colon, rest = line.partition(": ")
        if colon:
            found.setdefault(kind, []).append(rest)
    # A missing test, a no-rule line or a stored run's miss or stale line is a finding even beside a failed select.
    # A Python traceback also exits 1, so 1 alone is no report.
    if not found.keys() & {"missing-test", "no-rule", "pick-miss", "stale-case"} and (code != 0 or "changes" not in found):
        errors = [line for line in output.splitlines() if line.startswith(("ERROR ", "select-failed: "))]
        raise CannotRun("pick_check.py exited %d: %s" % (code, cut_list.joined(errors, 3) if errors else "no report"))
    # An `ERROR` line may hold a colon, so its start reads as a kind.
    unknown = sorted(kind for kind in found.keys() - set(pick_line_kinds()) if not kind.startswith("ERROR "))
    if unknown:
        raise CannotRun("pick_check.py printed an unknown line kind: %s" % cut_list.joined(unknown, 3))
    for hit in found.get("also", []):
        words = hit.rsplit(" ", 1 if hit.endswith(" gone") else 2)
        if words[0] in PICK_ALSO:
            PICK_ALSO[words[0]] = " ".join(words[1:])
    skips = found.get("skip-any", [""])[0]
    lines, cut = [], False
    for kind, grade in (("missing-test", "gap"), ("select-failed", "unknown"), ("no-rule", "gap"),
                        ("pick-miss", "gap"), ("stale-case", "unknown"),
                        ("shared", "partial"), ("whole-tree", None)):
        hits = [hit for hit in found.get(kind, []) if not hit.startswith("none known")]  # a profile with no whole-tree list
        if hits:
            detail = "%s (pick_check.py)" % cut_list.joined(hits, 3)
            lines.append("  %s: %s%s" % (kind, grade + " - " if grade else "", detail))
            cut = cut or bool(grade) and len(hits) > 3
    lines += ["  every-code-file: %s (pick_check.py)" % hit for hit in found.get("every-code-file", [])]
    if cut and PICK_EVERY:
        shown = '"%s"' % root if " " in root else root
        lines.append("  every hit: python3 ~/.claude/skills/ci-hygiene/pick_check.py --root %s --every-code-file" % shown)
    if found.keys() & {"missing-test", "no-rule", "pick-miss"}:
        verdict, code = "out", 1
    elif "stale-case" in found:  # a stored run that was not judged proves nothing about the pick
        verdict, code = "unknown", 2
    elif "shared" in found or skips.startswith("0 of "):
        verdict, code = "partial", 1
    else:
        verdict, code = "in shape", 0
    return finish("test-pick", lines, "%s - %s (pick_check.py)" % (verdict, "skip-any: " + skips if skips else "no score"), code)


# The `lag` group. A test file: a test path (TEST_PATH) with a code suffix, or a Swift or Go test by its name.
LAG_CODE = re.compile(r"\.(py|[cm]?[jt]sx?|sh|ps1|rb|go|rs|cs|swift)$", re.I)
LAG_NAMED_TEST = re.compile(r"Tests?\.swift$|_test\.(py|go)$")
# The tracked files a pin is read in: workflows, actions, the Makefile, shell scripts and the script folders.
LAG_SCRIPT = re.compile(r"^(\.github/|scripts/|tools/|bin/|Makefile$)|\.(sh|ps1)$|(^|/)action\.ya?ml$")
LAG_NOT_SCRIPT = re.compile(r"\.(md|txt|json|toml|png|jpg)$", re.I)
LAG_SETTINGS = "(?:%s)" % "|".join(re.escape(name) for name in children.SELVES)
LAG_HEX = r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])"
LAG_URL = re.compile(LAG_SETTINGS + r"""[^\s"']*?[/=@]""" + LAG_HEX, re.I)
LAG_ENV = re.compile(r"""\b\w*(?:claude_settings|settings_(?:ref|sha|commit|pin))\w*\s*[:=]\s*["']?""" + LAG_HEX, re.I)
LAG_REF = re.compile(r"""^\s*(?:-\s+)?ref:\s*["']?""" + LAG_HEX)
LAG_REPOSITORY = re.compile(r"""^\s*(?:-\s+)?repository:\s*["']?""" + LAG_SETTINGS + r"""["']?\s*$""", re.I)
LAG_ASSIGNED = re.compile(r"""\b(\w+)\s*[:=]\s*["']?""" + LAG_HEX)
LAG_BUILT = re.compile(LAG_SETTINGS + r"""/(?:\$\{\{\s*env\.|\$\{?)(\w+)""", re.I)
LAG_WHY = re.compile(r"\bpin(s|ned)?\b|\bat a full commit sha\b", re.I)
LAG_STATED = re.compile(r"\bpin(s|ned)?\s*:\s*[A-Za-z]{2,}", re.I)  # `pinned: <reason>`: one word of reason is enough
LAG_REASON = re.compile(r"\bpin(s|ned)?\s*:\s*\w|\b(so|because|until|since)\b", re.I)  # any other form needs four words
LAG_GRANT_FORM = 'YYYY-MM-DD HH:MM and quoted words, as in: owner, 2026-12-24 19:32 CST: "keep the pin"'  # full_grant's
LAG_NO_GRANT = " - no owner's grant cited as " + LAG_GRANT_FORM  # ends a pin line that strict counts
LAG_PIN_LINE = "pinned on purpose: "
LAG_UNREAD_LINE = "unknown: "
LAG_MAKE_VAR = re.compile(r"^(?:export[ \t]+)?(\w+)[ \t]*[?:]?=[ \t]*(.*?)[ \t]*$", re.M)


def lag_code_line(rel, line):
    """(code, comment) of one line: `//` comments in a JavaScript file, else `#` comments, quoted text skipped."""
    if re.search(r"\.[cm]?[jt]sx?$", rel):
        quote = None
        for at, ch in enumerate(line):
            if quote:
                quote = None if ch == quote else quote
            elif ch in "\"'`":
                quote = ch
            elif line.startswith(("//", "/*"), at):
                return line[:at], line[at:]
        return ("", line) if line.lstrip().startswith("*") else (line, "")
    code = (uncommented(line) or [""])[0]
    return code, line[len(code):]


def lag_with_block(codes, at):
    """The lines around line `at` at its indent or deeper: the mapping that holds it."""
    indent = len(codes[at]) - len(codes[at].lstrip(" -"))
    block = []
    for step in (-1, 1):
        number = at + step
        while 0 <= number < len(codes) and (not codes[number].strip()
                                            or len(codes[number]) - len(codes[number].lstrip(" -")) >= indent):
            block.append(codes[number])
            number += step
    return block


def lag_script_text(root, rel):
    """The text of a tracked script, None for a binary or deleted file. A workflow that is not UTF-8 is CannotRun; any
    other script is read with its bad bytes replaced, so a pin in it is still seen."""
    try:
        with open(os.path.join(root, *rel.split("/")), "rb") as handle:
            raw = handle.read()
    except FileNotFoundError:
        return None
    except OSError as err:
        raise CannotRun("%s cannot be read: %s" % (rel, one_line(err)))
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        if WORKFLOW.match(rel):
            raise CannotRun("%s cannot be read as UTF-8" % rel)
    return text_of(raw)


def lag_step_start(codes, at):
    """The first line of the workflow or action step that holds line `at`, or None when no step holds it. Not
    workflow_steps.step_blocks: that reads job blocks at one indent and keeps no line numbers."""
    def indent(number):
        return len(codes[number]) - len(codes[number].lstrip(" "))

    def dash(number):
        return codes[number].lstrip(" ").startswith("- ")

    def parent(number):
        for above in range(number - 1, -1, -1):
            if codes[above] and (indent(above) < indent(number) or indent(above) == indent(number) and dash(number)
                                 and not dash(above)):
                return above
        return None

    while at is not None:
        above = parent(at)
        if dash(at) and above is not None and codes[above].strip() == "steps:":
            return at
        at = above
    return None


def lag_pins(root, files):
    """[(file, line number, True when its comment says why, True when it cites a grant)] of each fetch of a claude-settings file at a fixed commit.
    The comment is the line's own, with the comment-only lines directly above it and above the first line of its step."""
    found = []
    for rel in files:
        if not LAG_SCRIPT.search(rel) or LAG_NOT_SCRIPT.search(rel) or TEST_PATH.search(rel):
            continue
        text = lag_script_text(root, rel)
        if text is None or not re.search(LAG_HEX, text):
            continue
        lines = [lag_code_line(rel, line) for line in text.split("\n")]
        codes = [code.rstrip() for code, _ in lines]
        assigned = {found_.group(1): at for at, code in enumerate(codes) for found_ in [LAG_ASSIGNED.search(code)] if found_}
        hits = set()
        for at, code in enumerate(codes):
            if re.match(r"\s*(-\s+)?uses:", code):
                continue
            if LAG_URL.search(code) or LAG_ENV.search(code):
                hits.add(at)
            elif LAG_REF.match(code) and any(LAG_REPOSITORY.match(line) for line in lag_with_block(codes, at)):
                hits.add(at)
            hits.update(assigned[name] for name in LAG_BUILT.findall(code) if name in assigned)
        for at in sorted(hits):
            parts = [lines[at][1]]
            for start in {at, lag_step_start(codes, at)} - {None}:
                block, above = [], start - 1
                while above >= 0 and not codes[above] and lines[above][1]:
                    block.insert(0, lines[above][1])
                    above -= 1
                parts = block + parts
            # Without the markers, so that a phrase which wraps onto the next comment line still reads.
            comment = " ".join(part.strip().lstrip("#/* ") for part in parts)
            why = bool(LAG_STATED.search(comment)) or (bool(LAG_WHY.search(comment) and LAG_REASON.search(comment))
                                                       and len(re.findall(r"[A-Za-z]{2,}", comment)) >= 4)
            found.append((rel, at + 1, why, full_grant(comment)))
    return found


def lag_json(path, shown):
    """The JSON object in the file at `path`, or None when there is no file. CannotRun when it cannot be read."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as err:  # ValueError: not UTF-8 or not JSON
        raise CannotRun("%s cannot be read: %s" % (shown, one_line(err)))
    if not isinstance(data, dict):
        raise CannotRun("%s is not a JSON object" % shown)
    return data


def lag_make_runs_test(root, targets, seen):
    """True, False or None (not read) for `make <targets>`, from the recipes of the root Makefile."""
    text = read(root, "Makefile")
    if text is None or not targets:
        return None
    values = dict(LAG_MAKE_VAR.findall(text))
    answers = []
    for target in targets:
        if target in seen:
            continue
        seen.add(target)
        rule = re.search(r"^%s[ \t]*:(?![:=])([^\n]*)((?:\n(?:\t[^\n]*|#[^\n]*|[ \t]*(?=\n)))*)" % re.escape(target),
                         text, re.M)
        if rule is None:
            answers.append(None)
            continue
        needs = rule.group(1).split("#")[0].split()
        if needs:
            answers.append(lag_make_runs_test(root, needs, seen))
        for line in rule.group(2).split("\n"):
            if line.startswith("\t"):
                line = re.sub(r"\$[({](\w+)[)}]", lambda m: values.get(m.group(1), m.group(0)), line.strip().lstrip("@-+"))
                answers.append(lag_script_runs_test(root, line, seen))
    return True if True in answers else None if None in answers else False


def lag_script_runs_test(root, script, seen):
    """True when a command of the shell text `script` is shown to test or build (ci_heavy's read), None when a command
    cannot be read, else False."""
    answers = []
    for segment in split_segments(strip_heredoc_bodies(script)):
        words = segment_tokens(strip_redirections(segment))
        if words is None:
            answers.append(None)
            continue
        while words and (words[0] in CI_SHELL_WORDS or ASSIGNMENT.match(words[0])):
            words = words[1:]
        if not words:
            continue
        if words[0] == "make":
            targets = [w for w in words[1:] if not w.startswith("-") and "=" not in w]
            answers.append(None if "-C" in words else lag_make_runs_test(root, targets, seen))
        elif words[0].startswith("$"):
            answers.append(None)
        else:
            answers.append(any(not CI_NOT_HEAVY.fullmatch(hit) for hit in cpu_heavy_hits([segment])))
    return True if True in answers else None if None in answers else False


def lag_step_runs_test(root, step):
    """True, False or None (not read): whether the workflow step runs a test or a build."""
    from workflow_steps import step_value
    if ci_runs_edited_tests(step, False):
        return True
    script = ci_script(step)
    if script.strip():
        return lag_script_runs_test(root, script, set())
    uses = ci_scalar(step_value(step, "uses"))
    return False if CI_DRAFT_LIGHT_USES.fullmatch(uses) or uses.startswith(CI_LIGHT_USES) else None


@functools.lru_cache(maxsize=1)
def lag_ci_job():
    """bin/ci-job as a module. Its file has no .py suffix, so the loader is named, and its entry point is
    __main__-guarded. Loaded only when a repo has the item, so the start line of any other repo pays nothing."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", "ci-job")
    loader = importlib.machinery.SourceFileLoader("ci_job_for_lag", path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def lag_ci_job_runs(root, step):
    """True when bin/ci-job would run the step, by its own `plan`; a tool this machine lacks does not count against it.
    One rule is added: ci-job reads a `needs` value in `env:` as empty, so such a step runs without its value."""
    from workflow_steps import step_env
    ci_job = lag_ci_job()
    if any(re.search(r"(?<![\w.-])needs\.", expr) for raw in step_env(step).values() for expr in ci_job.EXPR.findall(raw)):
        return False
    if ci_job.LOCAL_ACTION.fullmatch(ci_job.uses(step)) and not ci_job.known_action(step):
        return ci_job.if_held(step, True) is None  # `--step` runs a local action, which `plan` leaves to its caller
    state, why = ci_job.plan(step, True, ci_job.local_values("origin/main", "main", "HEAD", "HEAD"), root)[:2]
    return state == "run" or why.startswith(ci_job.TOOL_MISSING)


def lag_merge_fix(root, steps, homes):
    """What makes a merge run a test. `steps` are the workflows' steps; `homes` gives, for each, the own lines of the
    jobs that hold it."""
    tests = [step for step in {step for found in steps.values() for step in found} if lag_step_runs_test(root, step) is True]
    if tests and not any(lag_ci_job_runs(root, step) and not all(map(lag_ci_job().JOB_SETTING.search, homes[step]))
                         for step in tests):
        return ("bin/ci-job cannot run any step that runs a test (it reads no job-level env: or defaults:, not every if:, "
                "and no matrix, strategy or needs value in env or script) - add a named step that it can run, and list it "
                "in merge.readyChecks")
    return ("name a step that runs the tests and that bin/ci-job can run (no matrix, strategy or needs value in env or script, "
            "no matrix value in its if:, no job-level env: or defaults:), and list it in merge.readyChecks")


def lag_steps(root, files):
    """({name: [step blocks]}, why a workflow was not read, or None, {step block: [own lines of each job that holds
    it]}): `<job>:<step>` names its job, a bare name is a step of any job."""
    from workflow_steps import step_value, workflow_parts
    steps, unread, homes = {}, None, {}
    for rel in files:
        if not WORKFLOW.match(rel):
            continue
        try:
            text = read(root, rel)
            if text is None:
                raise ValueError("not UTF-8")
            flow = ci_jobs_text("\n".join(line.rstrip() for line in uncommented(text.lstrip("\ufeff"))))
            if not re.search(r"""^(["']?)jobs\1[ \t]*:""", flow, re.M):
                continue  # no job, so no step that a name could hide in
            for job, own, raw in workflow_parts(flow)[1]:
                if not raw and any(line.startswith("    steps:") for line in own):
                    raise ValueError("job %s: its steps are at an indent that is not read" % job)
                for step in raw:
                    homes.setdefault(step, []).append("\n".join(own))
                    name = ci_scalar(step_value(step, "name"))
                    for key in (name, "%s:%s" % (job, name)):
                        steps.setdefault(key, []).append(step)
        except ValueError as err:
            unread = "%s cannot be read: %s" % (rel, one_line(err))
    return steps, unread, homes


def lag_items(root):
    """([item lines], [lines that are no item: pinned on purpose, unknown]) of a child repo of the owner."""
    files = tracked(root)
    items, purposed, unread = [], [], None

    def item(name, why):
        items.append("  %s: gap - %s" % (name, why))

    try:
        listed = {name.casefold() for name, _ in children.parse(children.DEFAULT_FILE, children.read_lines(children.DEFAULT_FILE))}
    except children.Refused as err:
        raise CannotRun(str(err))
    slug = layout.repo_name(root)
    if slug not in listed:
        item("children.txt", "%s is not in claude-settings docs/children.txt, so a cloud lane here cannot merge - add it "
             "with lint/children.py add" % slug)
    try:
        where = layout.layout()["extras"]
        extras = lag_json(os.path.join(root, *where.split("/")), where)
        pbx, specs, lost_specs = ios_sources(root, files)
        if lost_specs and not (pbx or specs):
            unread = "%s cannot be read, so it is not known whether this is an iOS app" % lost_specs[0]
        waiting = layout.path(root, "waiting-data").strip("/") + "/" if extras is not None else "waiting/"
        screens = [f for f in files if os.path.splitext(f)[1].lower() in SCREEN_SUFFIXES
                   and not f.startswith(("docs/", "artifacts/", waiting)) and not TEST_PATH.search(f)]
        if extras is None:
            item("layout-extras.json", 'no %s, so tools read the legacy folders - add it with "rolled-out": true' % where)
        elif extras.get(layout.ROLLED_OUT) is not True:
            item("rolled-out mark", '%s has no "rolled-out": true, so tools read the legacy folders - add it' % where)
        if pbx or specs or screens:
            if not (extras or {}).get("kind"):
                item("kind", 'an app or screen repo with no "kind" in %s - name "ios" or "web"; one with both an iPhone app '
                     'and web files names "kind": "ios" and a "devices" list that holds %s and %s'
                     % (where, layout.DUO_FOLDED, layout.DUO_UNFOLDED))
            elif pbx or specs:
                held = {device["id"] for device in layout.devices(root) or []}
                if not {layout.DUO_FOLDED, layout.DUO_UNFOLDED} <= held:
                    item("Duo poses", "the devices of this iOS app lack a Duo pose - add %s and %s to %s"
                         % (layout.DUO_FOLDED, layout.DUO_UNFOLDED, where))
    except layout.LayoutError as err:
        raise CannotRun(str(err))
    config = lag_json(os.path.join(root, *".github/stamp.json".split("/")), ".github/stamp.json")
    merge = (config or {}).get("merge")
    if merge is not None and not isinstance(merge, dict):
        raise CannotRun(".github/stamp.json: merge is not an object")
    if config is None:
        item(".github/stamp.json", "not there - add it with a merge block")
    elif not merge:
        item(".github/stamp.json", "has no merge keys - add the merge block")
    else:
        ready, suites = merge.get("readyChecks"), merge.get("lintSuites")
        for key, value in (("readyChecks", ready), ("lintSuites", suites)):
            if value is not None and not (isinstance(value, list) and all(isinstance(v, str) for v in value)):
                raise CannotRun(".github/stamp.json: merge.%s is not a list of names" % key)
        steps, unread_flow, homes = lag_steps(root, files)
        groups = ready_job_groups(ready or [])
        keys = [("%s:%s" % (job, name), entry) for job, group in groups.items() for entry, name in group]
        missing = [entry for key, entry in keys if key not in steps]
        if missing and unread_flow:
            raise CannotRun(unread_flow)
        if (merge.get("requiredChecks") == "none"
                and any(LAG_NAMED_TEST.search(f) or TEST_PATH.search(f) and LAG_CODE.search(f) for f in files)):
            listed_steps = [*(key for key, _ in keys), *(suites or [])]
            answers = [lag_step_runs_test(root, step) for name in listed_steps for step in steps.get(name, [])]
            if unread_flow and any(name not in steps for name in listed_steps):
                answers.append(None)
            if True not in answers and None in answers:
                unread = "no test on merge: a listed step's command cannot be read"
            elif True not in answers:
                item("no test on merge", 'requiredChecks is "none" and no step of readyChecks or lintSuites runs a test, so '
                     "a merge runs no test - %s" % lag_merge_fix(root, steps, homes))
        for name in missing:
            if name in steps:  # only a job other than `checks` holds this bare name
                item("readyChecks", "job checks has no step named '%s', and the merge tool looks for a bare name there - "
                     "write it as <job>:<step>" % name)
            else:
                item("readyChecks", "no workflow step is named '%s' - name a step that exists" % name)
    for rel, number, why, granted in lag_pins(root, files):
        if why:
            purposed.append("  %s%s:%d%s" % (LAG_PIN_LINE, rel, number, "" if granted else LAG_NO_GRANT))
        else:
            item("pinned commit", "%s:%d fetches claude-settings at a fixed commit - read the file from the folder that a "
                 "`uses: ...@stable` step downloads. A job that holds signing secrets keeps its pin only with the owner's "
                 'grant: cite it in a comment "pinned: <reason>" on that line, above it or above its step, as %s'
                 % (rel, number, LAG_GRANT_FORM))
    if unread and not items:
        raise CannotRun(unread)
    if unread:
        purposed.append("  %s%s" % (LAG_UNREAD_LINE, unread))
    return items, purposed


def probe_lag(root):
    slug = layout.repo_name(root)
    if slug in {name.casefold() for name in children.SELVES}:
        return finish("lag", [], "n/a - this is claude-settings", 0)
    if slug is None:
        raise CannotRun("no GitHub origin to read")
    if not children.is_owners(slug):
        return finish("lag", [], "n/a - not one of the owner's repos", 0)
    items, purposed = lag_items(root)
    if items:
        return finish("lag", items + purposed, "out - %d item(s)" % len(items), 1)
    return finish("lag", purposed, "in shape", 0)


# Path parts that hold no product file, beside check_copied_lists.is_test.
NOT_PRODUCT = re.compile(r"(^|/)(fixtures?|__snapshots__|snapshots?|records)/", re.I)
# The event and activity names of GitHub's workflow syntax: a file that spells one holds no list of the repo's own.
GITHUB_WORKFLOW_NAMES = frozenset((
    "branch_protection_rule", "check_run", "check_suite", "create", "delete", "deployment", "deployment_status",
    "discussion", "discussion_comment", "fork", "gollum", "issue_comment", "issues", "label", "merge_group", "milestone",
    "page_build", "public", "pull_request", "pull_request_review", "pull_request_review_comment",
    "pull_request_target", "push", "registry_package", "release", "repository_dispatch", "schedule", "status", "watch",
    "workflow_call", "workflow_dispatch", "workflow_run", "opened", "synchronize", "reopened", "ready_for_review",
    "converted_to_draft", "auto_merge_enabled", "auto_merge_disabled", "review_requested", "labeled", "unlabeled"))


def graded(group, items, notes):
    """The group line and exit code of a row whose every item is a gap."""
    if items:
        return finish(group, items + notes, "out - %d item(s)" % len(items), 1)
    return finish(group, notes, "in shape", 0)


def renames(root):
    """{old path: {each path git's rename detection says it became}} over the history of HEAD."""
    done = git_ok(root, "-c", "core.quotepath=off", "log", "-M", "--diff-filter=R", "--name-status", "--format=", "-z", "HEAD")
    if done is None or done.returncode != 0:
        raise CannotRun("git log: the renames cannot be read")
    fields = (f.lstrip("\n") for f in done.stdout.decode("utf-8", "replace").split("\0"))
    fields = [f for f in fields if f]
    found = {}
    for old, new in zip(fields[1::3], fields[2::3]):
        found.setdefault(old, set()).add(new)
    return found


def head_text(root, rel):
    done = git_ok(root, "cat-file", "blob", "HEAD:" + rel)
    if done is None or done.returncode != 0:
        raise CannotRun("git cat-file: %s cannot be read" % rel)
    return done.stdout.decode("utf-8", "replace").replace("\r\n", "\n")


def like_content(root, old, new):
    """True when the text `old` held before it was deleted is at least half of what `new` holds, git's own bar for a
    rename: the two halves of a move may sit in two commits."""
    done = git_ok(root, "--literal-pathspecs", "log", "-1", "--no-renames", "--diff-filter=D", "--format=%H", "HEAD", "--", old)
    if done is None or done.returncode != 0:
        raise CannotRun("git log: the delete of %s cannot be read" % old)
    commit = done.stdout.decode().strip()
    if not commit:
        return False
    was = git_ok(root, "cat-file", "blob", "%s^:%s" % (commit, old))
    if was is None or was.returncode != 0:
        raise CannotRun("git cat-file: %s before its delete cannot be read" % old)
    lines = was.stdout.decode("utf-8", "replace").replace("\r\n", "\n").splitlines()
    return bool(lines) and difflib.SequenceMatcher(None, lines, head_text(root, new).splitlines(), autojunk=False).ratio() >= 0.5


def new_home(root, cite, named, renamed, files):
    """The tracked path the gone path `cite` became, or None: the end of git's own renames of it, in one step or more, else
    `named`, the one tracked file of its name, when that holds like content."""
    seen, left, ends = {cite}, [cite], []
    while left:
        for after in sorted(renamed().get(left.pop(0), ())):
            if after not in seen:
                seen.add(after)
                left.append(after)
                if after in files:
                    ends.append(after)
    if ends:
        return named if named in ends else ends[0]
    return named if named and like_content(root, cite, named) else None


DAY = r"20\d\d-\d\d-\d\d"


def of_its_day(rel):
    """True for a page under a folder named for a date, which records that day."""
    return bool(re.search(DAY, posixpath.dirname(rel)))


def tells_of_the_move(line, new, runs):
    """True when `line` also names `new` or the folder of `new`, so it speaks of the move itself. `runs` is the pattern of a
    path in prose."""
    folder = posixpath.dirname(new)
    for run in runs.finditer(line):
        found = run.group(0)
        if found.rstrip(".-") == new or (folder and "/" in found and found.rstrip("./-") == folder):
            return True
    return False


def probe_stale_cites(root):
    files = set(tracked(root))
    if not any(rel.endswith(".md") for rel in files):
        return finish("stale-cites", [], "n/a - no tracked .md file", 0)
    import stale_cites  # the one home of what a dead cite is
    try:
        found = stale_cites.scan_tree("HEAD", root=root)[0]
    except (stale_cites.Unknown, OSError) as err:
        raise CannotRun(one_line(err))
    items, notes = [], []
    renamed = functools.lru_cache(maxsize=1)(lambda: renames(root))  # one git log, and none without a dead path to judge

    @functools.lru_cache(maxsize=None)
    def page(rel):
        rows = head_text(root, rel).split("\n")
        return rows, stale_cites.fenced_lines(rows)

    for (rel, number, code), messages in sorted(found.items()):
        if posixpath.basename(rel).lower().startswith("changelog"):
            continue
        rows, fenced = page(rel)
        if number in fenced:
            continue
        # A dated page records its day, so its cites stand, save a cite of a file that sits in the page's own folder.
        own = posixpath.dirname(rel) if of_its_day(rel) else None
        for message in messages:
            if code == "STALE003":
                # Only a move counts. A record may speak of a file that is gone, and `...` elides a path.
                # STALE001 is the mark the range check asks for on a gone path, so it holds here too.
                if "..." in message.cite or "STALE001" in stale_cites.disabled(rows[number - 1]):
                    continue
                # A dated page's own file, cited by a wrong path, needs no move in git to be the place meant.
                # Its name alone may be another file's, so the cite names the page's folder or holds that folder's date, or
                # the page is named for that file, as `x-notes.md` is for `x.html`.
                beside, stem = None, posixpath.splitext(posixpath.basename(message.cite))[0]
                if own is not None and (posixpath.basename(posixpath.dirname(message.cite)) == posixpath.basename(own)
                                        or re.findall(DAY, own)[-1] in message.cite
                                        or posixpath.basename(rel) == stem + "-notes.md"):
                    beside = posixpath.join(own, posixpath.basename(message.cite))
                new = beside if beside in files else new_home(root, message.cite, message.moved_to, renamed, files)
                # A file name as common as these two says nothing about where this one went.
                if posixpath.basename(new or message.moved_to or "") in ("", "notes.md", "README.md"):
                    continue
                if own is not None and (new is None or posixpath.dirname(new) != own):
                    continue
                if new is None:
                    # Not indented: strict adds a group's indented lines to its first miss.
                    notes.append("not counted: %s line %d: no such file - %s" % (rel, number, message.cite))
                    continue
                if tells_of_the_move(rows[number - 1], new, stale_cites.RUN_RE):
                    continue
                message = "%s moved to %s" % (message.cite, new)
            elif own is not None and posixpath.dirname(message.split(":", 1)[0]) != own:
                continue
            items.append("  %s line %d: gap - %s %s" % (rel, number, code, message))
    return graded("stale-cites", items, notes)


def probe_artifacts(root):
    import check_artifact_cites as cites  # the one home of what an artifact cite must be
    seen = {}
    try:
        fails, listed = cites.check(root, "list", seen)
    except (cites.Unknown, layout.LayoutError, OSError) as err:
        raise CannotRun(one_line(err))
    if not seen.get("records") and not seen.get("steps"):
        return finish("artifacts", [], "n/a - no decision, debt or roadmap step", 0)
    items = []
    for line in fails:
        where, _, what = line.removeprefix(cites.FAIL).partition(": ")
        items.append("  %s: gap - %s" % ("unregistered cite" if what.startswith("artifact:") else "bare link", where))
    notes = ["  in a roadmap step, not counted: " + line.removeprefix(cites.LIST) for line in listed]
    if seen.get("steps") is None:
        # Not indented: strict adds a group's indented lines to its first miss, and this says nothing against the child.
        notes.append("the roadmap steps are unknown: origin holds no record branch")
    return graded("artifacts", items, notes)


def marked_generated(root, paths):
    """The `paths` that .gitattributes marks as generated, from one git start."""
    try:
        done = _nowindow.run(["git", "-C", root, "check-attr", "-z", "--stdin", "linguist-generated", "generated"],
                             input="".join(p + "\0" for p in paths).encode("utf-8"), capture_output=True)
    except OSError as err:
        raise CannotRun("git: %s" % err)
    if done.returncode != 0:
        raise CannotRun("git check-attr: %s" % done.stderr.decode(errors="replace").strip())
    fields = done.stdout.decode("utf-8", "replace").split("\0")
    return {path for path, value in zip(fields[0::3], fields[2::3]) if value in ("set", "true")}


def probe_lists(root):
    import check_copied_lists as copies  # the one home of what a copy is
    try:
        paths = copies.tracked(root)
        if not paths:
            return finish("lists", [], "n/a - no tracked .py, .json or workflow file", 0)
        marked = marked_generated(root, paths)

        def product(rel):
            """A file a person mends: no test, no fixture, and nothing a generator writes."""
            if copies.is_test(rel) or NOT_PRODUCT.search(rel) or rel in marked:
                return False
            text = read(root, rel)  # None: scan_all names the file it cannot read
            return text is None or not says_generated(text)

        rows, unread, _ = copies.scan_all(root, product, calls=False)
    except (copies.Unread, OSError) as err:
        raise CannotRun(one_line(err))
    items = []
    for row in rows:
        # A line with no home is a copy-of marker's or a kept row's. A marker may name a test, which is not read here.
        if isinstance(row, copies.Row) and not row.names <= GITHUB_WORKFLOW_NAMES:
            items.append("  %s line %d: gap - held by %s:%d" % (row.path, row.line, row.home, row.home_line))
    unread = [one_line(line).removeprefix("unknown: ") for line in unread]
    if unread and not items:
        raise CannotRun("; ".join(unread))
    return graded("lists", items, ["  unread file: unknown - " + line for line in unread])


# The groups that read a child's whole tracked tree: `secrets`, `scripts`, `markers` and `map`.
KEY_HEADER = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
KEY_BODY_LINE = re.compile(r"[A-Za-z0-9+/]{60}")
ARMOR_FIELD = re.compile(r"[A-Za-z-]+: .*")  # a header line of an armored key, as `Proc-Type:`
ESCAPED_NEWLINE = re.compile(r"(?:\\r)?\\n")  # a key on one line of a JSON or code string
MAKEFILE = re.compile(r"(^|/)((GNU)?[Mm]akefile|[^/]+\.mk)$")
RUN_KEY = re.compile(r"^([ \t]*)(- +)?run:[ \t]+(\S.*?)[ \t]*$")
JS_IMPORT = re.compile(r"""\b(?:from|import|require)\b\s*\(?\s*(['"])(\.{1,2}/[^'"\n]+)\1""")
JS_ENDS = sorted(guard_browser._JS_EXT)  # what a relative import may leave off
MAP_SCRIPTS = os.path.join(os.path.dirname(HERE), "skills", "plain-english-map", "scripts")
# The `pattern)` that opens a `case` arm, with the `case ... in` before it on a one-line case. Something must follow
# it, so the end of a subshell or a substitution is left alone. An alternative arm is split at its bar before this.
CASE_ARM = re.compile(r"""^\s*(?:(?:do|then|else|\{)\s+)*"""  # the word that opens a body may stand before it
                      r"""(?:case\s+(?:"[^"\n]*"|(?:\$\(\([^()\n]*\)\)|\$\([^()\n]*\)|`[^`\n]*`|\$(?!\()|[^\s$`])+)\s+in\s+)?"""
                      r"""\(?(?:"[^"\n]*"|'[^'\n]*'|\\.|[^\s()"'`$\\;&|<>])+\s*\)(?=\s*[^\s)])""")
# The head of a function, `name()` or `function name`. The body behind it is read as the same line outside one is.
FUNCTION_HEAD = re.compile(r"^\s*(?:function\s+[\w.:-]+(?:\s*\(\s*\))?|[\w.:-]+\s*\(\s*\))\s*")
SHELL_SET = re.compile(r"([A-Za-z_]\w*)(\+?)=(.*)", re.S)
JOB_LIST = re.compile(r"\$\(\s*jobs\s+-[rs]*p[rs]*\s*\)|`\s*jobs\s+-[rs]*p[rs]*\s*`")  # the script's own jobs, as `$!`
# Only the `.launch...(` half of a launch: a comment may stand between it and the browser's name.
LAUNCH_CALL = re.compile(r"\.\s*(?:launch|launchPersistentContext|launch_persistent_context)\s*\(")


def tracked_bytes(root, rel):
    """The bytes of a tracked file, b"" for a link or a submodule (it holds no text of its own), None when unreadable."""
    path = os.path.join(root, *rel.split("/"))
    if os.path.islink(path) or os.path.isdir(path):
        return b""
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def file_item(rel, detail):
    """One gap item line. A `:` in the path would end the line's label."""
    return "  %s: gap - %s" % (rel.replace(":", "%3A"), detail)


def finish_files(group, items, unread, clean):
    """The verdict of a group that prints one item line per file: a gap stands beside an unread file."""
    if items:
        return finish(group, items + unread_lines(unread), "out - %d file(s)" % len(items), 1)
    if unread:
        return finish(group, unread_lines(unread), "unknown - %d file(s) cannot be read" % len(unread), 2)
    return finish(group, [], clean, 0)


def key_line(text):
    """The line number of the first private key with a body in `text`, or None."""
    parts = [(number, part.strip(" \t\r\"'`+,")) for number, line in enumerate(text.split("\n"), 1)
             for part in ESCAPED_NEWLINE.split(line.replace("\\/", "/"))]  # JSON may escape a slash
    for at, (number, part) in enumerate(parts):
        if not KEY_HEADER.search(part):
            continue
        after = next((p for _, p in itertools.islice(parts, at + 1, None) if p and not ARMOR_FIELD.fullmatch(p)), "")
        if KEY_BODY_LINE.match(after):
            return number
    return None


def probe_secrets(root):
    items, unread = [], []
    for rel in tracked(root):
        found = []
        named = names_secret_file(rel.rsplit("/", 1)[-1].lower())
        raw = tracked_bytes(root, rel)
        if named and not (raw == b"" and TEST_PATH.search(rel)):
            found.append("a secret file name")
        if raw is None:
            unread.append(rel)
        else:
            number = key_line(text_of(raw) or "")
            if number:
                found.append("a private key at %s:%d" % (rel, number))
        if found:
            items.append(file_item(rel, "; ".join(found)))
    return finish_files("secrets", items, unread, "in shape - no secret name or private key")


def import_paths(rel, text, lang, files):
    """The tracked files that script `rel` imports by a relative path."""
    folder = posixpath.dirname(rel)
    wanted = []
    if lang == "js":
        masked, plain = guard_browser._mask(text, "js")
        for found in JS_IMPORT.finditer(plain):
            if masked[found.start()] != plain[found.start()]:
                continue  # the word sits inside a string
            base = posixpath.normpath(posixpath.join(folder, found.group(2)))
            stem = base[:-3] if base.endswith(".js") else None  # TypeScript imports `./x.js` for x.ts
            wanted.append([base, *(base + end for end in JS_ENDS), *(base + "/index" + end for end in JS_ENDS),
                           *([stem + ".ts", stem + ".tsx"] if stem else [])])
    else:
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names, level = [alias.name for alias in node.names], 0
            elif isinstance(node, ast.ImportFrom):
                level = node.level
                names = [node.module] if node.module else [alias.name for alias in node.names]
            else:
                continue
            up = posixpath.join(folder, *[".."] * max(level - 1, 0))
            for name in names:
                base = posixpath.normpath(posixpath.join(up, *name.split(".")))
                wanted.append([base + ".py", base + "/__init__.py"])
    found = (next((path for path in paths if path in files), None) for paths in wanted)
    return sorted({path for path in found if path and path != rel})


def browser_hits(root, rel, text, lang, files, unread):
    """guard_browser's hits of the script `rel`. Its imports may hold the switches; a launch of an imported file is
    that file's own hit, so it is taken off here."""
    # The scan is slow, and it can hit only a launch call, or a spawn call in a file that names a Chrome.
    spawn = guard_browser._JS_SPAWN if lang == "js" else guard_browser._PY_SPAWN
    if not (LAUNCH_CALL.search(text)
            or guard_browser._CHROME_NAME.search(text) and spawn.search(text)):
        return []
    if not guard_browser.file_hits(rel, text):
        return []
    whole, theirs = [text], collections.Counter()
    for path in import_paths(rel, text, lang, files):
        raw = tracked_bytes(root, path)
        if raw is None:
            unread.append(path)
            continue
        other = text_of(raw) or ""
        whole.append(other)
        theirs.update(guard_browser.file_hits(path, other))
    return list(collections.Counter(guard_browser.file_hits(rel, "\n".join(whole))) - theirs)


def job_pid_refs(calls):
    """The words that expand to pids of jobs the script started: each variable that only `=` sets, to words that are
    each `$!` or such a variable (itself included, as in a list that grows), and that no `for`, `read`, `+=` or
    `printf -v` sets."""
    parts, other = collections.defaultdict(set), set()
    for tokens in calls:
        for word in tokens:
            found = SHELL_SET.fullmatch(word)
            if found:
                name, added, value = found.groups()
                parts[name].update(value.split())
                if added:
                    other.add(name)
        other.update(tokens[at + 1] for at, word in enumerate(tokens[:-1]) if word == "for")
        index = resolve_command(tokens)
        if index is not None and tokens[index] == "read":
            other.update(tokens[index + 1:])
        if index is not None and tokens[index] == "printf":
            flag, name = (tokens[index + 1:index + 3] + ["", ""])[:2]
            if flag.startswith("-v"):
                other.add(flag[2:] or name)
    mine, refs = set(), {"$!"}
    while True:  # one more round for each variable that takes another's pids
        new = [name for name, words in parts.items() if name not in mine | other and words & refs
               and words <= refs | {"$%s" % name, "${%s}" % name}]
        if not new:
            return refs - {"$!"}
        mine.update(new)
        refs.update(form % name for name in new for form in ("$%s", "${%s}"))


def bare_word(word):
    """`word` less the `&` and the closing brackets of a subshell that are glued to its end."""
    word = word.rstrip("&")
    while word.endswith(")") and word.count(")") > word.count("("):
        word = word[:-1].rstrip("&")
    return word


def kills_own_jobs_only(tokens):
    """True when a `kill` or `pkill -P` segment can reach no process but the script's own: each target is `$!`, or
    for `kill` the script's own group (`0`) or the group of its job (`-$!`), or the signal is 0, which sends none."""
    index = resolve_command(tokens)
    if index is None or any(os.path.basename(word) == "xargs" for word in tokens[:index]):
        return False
    tool, rest = os.path.basename(tokens[index].lstrip("(")), tokens[index + 1:]
    own = {"$!"}
    if tool == "pkill":
        targets = guard_kill.parent_filter_pids(rest) or []
    elif tool == "kill":
        if rest[:1] == ["-0"] or rest[:2] in (["-s", "0"], ["-n", "0"]):
            return True
        own = {"$!", "-$!", "0"}
        targets, skip = [], False
        for word in rest:
            if skip:
                skip = False
            elif word in guard_kill.KILL_SIGNAL_ARG_FLAGS or word.endswith((">", "<")):
                skip = True
            else:
                word = bare_word(word)
                if word and not (word.startswith("-") and word != "-$!" or ">" in word or "<" in word):
                    targets.append(word)
    else:
        return False
    return bool(targets) and all(bare_word(word) in own for word in targets)


def kill_reads(script):
    """The machine-wide kills of one shell script, read as hooks/guard.py reads a command, and past it: the arm of a
    `case` and the script of a `trap` are commands too, and a kill of the script's own jobs is none.

    Known limit: a variable is judged by all its assignments in the script, not by the one in force at the kill."""
    stripped = JOB_LIST.sub("$!", strip_heredoc_bodies(script))
    texts = [stripped, *substitution_commands(script, stripped)]
    texts += guard_kill.nested_kill_texts(texts)
    read = []  # one list of (tokens, the separator that ends them) for each text
    for text in texts:  # grows with the script of each trap
        ends, calls = [], []
        for segment, end in zip(split_segments(text, ends), ends):
            if not segment.strip():
                calls.append((None, end))
                continue
            tokens = segment_tokens(CASE_ARM.sub("", FUNCTION_HEAD.sub("", segment)))
            index = resolve_command(tokens) if tokens else None
            if index is not None:
                if any(word == "command" and re.fullmatch("-p?[vV]p?", flag)
                       for word, flag in zip(tokens[:index], tokens[1:index])):
                    tokens = None  # `command -v pkill` asks where it is and runs nothing
                elif os.path.basename(tokens[index]) == "trap":
                    body = next((word for word in tokens[index + 1:] if not word.startswith("-")), "")
                    if body and body not in texts:
                        inner = [body, *substitution_commands(body, body)]
                        texts += inner + guard_kill.nested_kill_texts(inner)
            calls.append((tokens, end))
        read.append(calls)
    jobs = job_pid_refs([tokens for calls in read for tokens, _ in calls if tokens])
    hits, every = [], []
    for calls in read:
        previous, piped = None, []
        for tokens, end in calls:
            if tokens is None:
                if not (piped and end != "|"):  # a line may end at a pipe, and the next line goes on with it
                    previous, piped = None, []
                continue
            own = jobs | {"$!"}
            tokens = ["$!" if bare_word(word) in own else
                      "-$!" if word[:1] == "-" and bare_word(word[1:]) in own else word for word in tokens]
            if not kills_own_jobs_only(tokens):
                every.append(tokens)
            hit = (guard_kill.kill_hit(tokens) or guard_kill.kill_fed_by_name(tokens)
                   or guard_kill.kill_fed_by_pipe(tokens, previous, piped))
            index = resolve_command(tokens)
            if not hit and index is not None and os.path.basename(tokens[index]) == "pkill" \
                    and guard_kill.kills_group_pid(tokens):
                hit = "pkill -P 1"  # the children of init are every orphan on the machine
            hits += [hit] if hit else []
            previous = tokens
            piped = piped + [tokens] if end == "|" else []
    hit = guard_kill.lsof_pids_reach_kill(every)
    return hits + ([hit] if hit else [])


def delete_after_cd(script):
    """guard_rm_var's hits of one shell script, none when `set -e` stands at each `cd`."""
    text = strip_heredoc_bodies(script)
    first = text.split("\n", 1)[0]
    stops = first.startswith("#!") and any(word.startswith("-") and "e" in word for word in first.split()[1:])
    for segment in split_segments(text):
        tokens = segment_tokens(segment) or []
        if tokens[:1] == ["set"]:
            for at, word in enumerate(tokens[1:], 1):
                if word[:1] in ("-", "+") and ("e" in word[1:] or word[1:] == "o" and tokens[at + 1:at + 2] == ["errexit"]):
                    stops = word[0] == "-"
        elif not stops and guard_rm_var._cd_word(segment) is not None:
            return guard_rm_var.rm_after_cd_hits(text)
    return []


def run_blocks(text):
    """The script of each `run:` key of a workflow or action file, at any indent."""
    from all_jobs_passed_rules import yaml_scalar
    lines, at = text.split("\n"), 0
    while at < len(lines):
        found = RUN_KEY.match(lines[at])
        at += 1
        if not found:
            continue
        column = len(found.group(1)) + len(found.group(2) or "")
        value = drop_comment(found.group(3))
        body = block_scalar(value, lines[at:], column + 1)
        if body is None:
            yield yaml_scalar(value)
            continue
        yield body
        while at < len(lines) and (not lines[at].strip() or len(lines[at]) - len(lines[at].lstrip(" ")) > column):
            at += 1  # a `run:` line inside this script is its text, not a key


def shell_scripts(rel, text):
    """(script, True when a delete after a cd counts) for each shell script that the file `rel` holds, or None when
    the file holds no place for one. ValueError when a package.json does not parse."""
    if MAKEFILE.search(rel):  # each recipe line is its own shell
        lines = MAKE_CONTINUATION.sub(" ", text).split("\n")
        return [(line.lstrip("\t " + MAKE_RECIPE_PREFIXES).replace("$$", "$"), True)
                for line in lines if line.startswith("\t")]
    if rel == "package.json" or rel.endswith("/package.json"):
        held = json.loads(text or "{}")
        scripts = held.get("scripts") if isinstance(held, dict) else None
        if not isinstance(scripts, dict):
            return None
        return [(value, True) for value in scripts.values() if isinstance(value, str)]
    if WORKFLOW.match(rel) or ACTION_FILE.search(rel):
        return [(script, False) for script in run_blocks(text)]
    return None


def probe_scripts(root):
    files = tracked(root)
    known = set(files)
    items, unread, seen = [], [], False
    for rel in files:
        name = rel.rsplit("/", 1)[-1]
        ext = os.path.splitext(name)[1].lower()
        holder = MAKEFILE.search(rel) or name == "package.json" or WORKFLOW.match(rel) or ACTION_FILE.search(rel)
        if not (holder or not ext or guard_browser._lang_of(rel, "")):
            continue
        raw = tracked_bytes(root, rel)
        if raw is None:
            unread.append(rel)
            continue
        text = text_of(raw)
        if text is None:
            continue
        text = text.lstrip("\ufeff").replace("\r\n", "\n")  # a CRLF file or a marked one is the same script
        lang = guard_browser._lang_of(rel, text)
        found, scripts = [], None
        if lang in ("js", "py"):
            seen = True
            found += ["a browser launch with no mock keychain: %s" % one_line(hit)
                      for hit in browser_hits(root, rel, text, lang, known, unread)]
        elif lang == "sh":
            scripts = [(text, True)]
        else:
            try:
                scripts = shell_scripts(rel, text)
            except ValueError:
                if not TEST_PATH.search(rel):  # a broken package.json there is a test's input
                    unread.append(rel)
        if scripts is not None:
            seen = True
            for script, deletes in scripts:
                found += ["a machine-wide kill: %s" % one_line(hit) for hit in kill_reads(script)]
                if deletes:
                    found += ["a delete after a cd: %s" % one_line(hit) for hit in delete_after_cd(script)]
        if found:
            items.append(file_item(rel, "; ".join(dict.fromkeys(found))))
    return finish_files("scripts", items, sorted(set(unread)), "in shape - no breach" if seen else "n/a - no script")


def probe_markers(root):
    try:
        tree = _nowindow.run(["git", "-C", root, "hash-object", "-t", "tree", "--stdin"], input=b"", capture_output=True)
    except OSError as err:
        raise CannotRun("git: %s" % err)
    if tree.returncode != 0:
        raise CannotRun("git cannot name the empty tree")
    done = guard_merge._diff_check(root, [tree.stdout.decode().strip(), "HEAD"])
    if done is None or done.returncode not in (0, 2):  # 2: `--check` found something
        raise CannotRun("git diff --check did not run over HEAD")
    # _kinds_of reads a failed git read as a file with no marker, so each read it makes is watched here.
    git, failed = guard_merge._git, []

    def watched(*args):
        got = git(*args)
        if got is None or got.returncode != 0:
            failed.append(args[-1].partition(":")[2])
        return got

    guard_merge._git = watched
    try:
        found = guard_merge._kinds_of(done, root, "HEAD")
    finally:
        guard_merge._git = git
    items = [file_item(name, "a full triplet of conflict markers") for name, kinds in found.items()
             if guard_merge._triplet_file({name: kinds})]
    return finish_files("markers", items, sorted(set(failed)), "in shape - no conflict markers")


def node_run(node, args, root):
    """(exit code, output) of one node run in `root`, stopped only on a hang."""
    try:
        code, out, hung = _nowindow.run_until_hang([node, *args], cwd=root, stdin=subprocess.DEVNULL,
                                                   stderr=subprocess.STDOUT)
    except OSError as err:
        raise CannotRun("node: %s" % one_line(err))
    if hung:
        raise CannotRun("node hung")
    return code, out


def probe_map(root):
    if "map.config.json" not in tracked(root):
        return finish("map", [], "n/a - no map.config.json", 0)
    node = shutil.which("node")
    if not node:
        raise CannotRun("node is not installed")
    loader = pathlib.Path(MAP_SCRIPTS, "lib", "lazy-typescript.mjs").as_uri()  # the skill's one typescript import
    code, _ = node_run(node, ["--input-type=module", "-e",
                              "const {default: ts} = await import(process.argv[1]); ts.version;", loader], root)
    if code != 0:
        raise CannotRun("node cannot load typescript for map-check")
    code, out = node_run(node, [os.path.join(MAP_SCRIPTS, "map-check.mjs")], root)
    if code == 0:
        return finish("map", [], "in shape - map-check passes", 0)
    if code != 1:
        raise CannotRun("map-check exit %s" % code)
    failed = [line.split()[1] for line in out.splitlines() if line.startswith("[FAIL] ")]
    if not failed:
        raise CannotRun("map-check exit 1 with no [FAIL] line")
    detail = "map-check fails: %s" % ", ".join(failed)
    return finish("map", [file_item("map.config.json", detail)], "out - the map check fails", 1)


TV_ALIASES = {"nodejs": "node", "golang": "go"}
TV_HOME_FILES = VERSION_HOME_FILES  # root files only
TV_PLAIN_HOMES = {".nvmrc": "node", ".node-version": "node", ".python-version": "python"}
TV_KNOWN = {"python", "node", "go"}  # read on any step, beside each tool a home or a setup action names
TV_READS_TOOL_VERSIONS = {"python", "node"}  # setup-go reads a `golang` line there and no `go` line, so no edit tells it to
TV_ACTION = re.compile(r"(^|/)action\.ya?ml$")
TV_SETUP = re.compile(r"(?:^|/)setup-([a-z0-9]+)(?:@|$)")
TV_USES = re.compile(r"""^([ ]*(?:-[ ]+)?)(["']?)uses\2[ ]*:[ ]*(.*)$""")
TV_FLOW = re.compile(r"""^\s*(?:-\s*|[\w-]+:\s*)\{.*\buses["']?\s*:""")
TV_INPUT = re.compile(r"\b([a-z][a-z0-9]*)-version(?:-file)?\b", re.I)
TV_EXPRESSION = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")
TV_LITERAL = re.compile(r"v?(\d+(?:\.\d+)*)((?:\.[xX*])*)")
TV_ENGINE = re.compile(r"\s*(>=|<=|>|<|\^|~|)\s*v?(\d+(?:\.\d+)*)(?:\.[xX*])*(?=\s|$|[<>^~])")
TV_VERSION_FILE = {"python", "node", "go", "java"}  # the tools whose setup action has a `<tool>-version-file` input
TV_NO_EXPRESSION = "the version is an expression that is not read - %s"
TV_NO_STEP = "its step or its with: is not read"


def tv_indent(line):
    return len(line) - len(line.lstrip(" "))


def tv_rows(root, rel):
    """[(code, comment) per line] of a tracked file, or None when it is not UTF-8 text."""
    text = read(root, rel)
    if text is None:
        return None
    return [lag_code_line(rel, line) for line in text.lstrip("\ufeff").split("\n")]


def tv_views(rows):
    """(full, blank): each line without its comment. A block scalar's body is kept whole in `full` and emptied in
    `blank`, so no `uses:` or key inside a `run:` text is read."""
    full, blank, column = [], [], None
    for code, comment in rows:
        line = code + comment
        if column is not None and (not line.strip() or tv_indent(line) > column):
            full.append(line.rstrip())
            blank.append("")
            continue
        column = len(re.match(r"[ -]*", code).group(0)) if BLOCK_HEADER.search(code) else None
        full.append(code.rstrip())
        blank.append(code.rstrip())
    return full, blank


def tv_under(blank, at):
    """The indexes of the lines under the key at line `at`: deeper lines, and `- ` items at the key's own column."""
    column = len(re.match(r"[ -]*", blank[at]).group(0))
    under = []
    for number in range(at + 1, len(blank)):
        line = blank[number]
        if line and not (tv_indent(line) > column or tv_indent(line) == column and line.lstrip().startswith("- ")):
            break
        under.append(number)
    return under


def tv_step_lines(blank, start):
    """The line indexes of the step whose `- ` is on line `start`."""
    dash = tv_indent(blank[start])
    return [start] + list(itertools.takewhile(lambda n: not blank[n] or tv_indent(blank[n]) > dash, range(start + 1, len(blank))))


def tv_children(blank, at):
    """{key: (the value as written, line index)} of the direct keys under line `at`."""
    under = [number for number in tv_under(blank, at) if blank[number]]
    pad = min((tv_indent(blank[number]) for number in under), default=0)
    keys = {}
    for number in under:
        found = re.match(r" {%d}([\w.-]+):(.*)$" % pad, blank[number])
        if found:
            keys[found.group(1)] = (found.group(2).strip(), number)
    return keys


def tv_parent(blank, at):
    for number in range(at - 1, -1, -1):
        if blank[number] and tv_indent(blank[number]) < tv_indent(blank[at]):
            return number
    return None


def tv_job(blank, at):
    """The line of the job that holds line `at`, or None."""
    while at is not None:
        above = tv_parent(blank, at)
        if above is not None and blank[above].rstrip() == "jobs:":
            return at
        at = above
    return None


def tv_values(text):
    """The version texts of one YAML value: a scalar, a flow list, or the lines of a block scalar."""
    if "\n" in text:
        return [word for line in text.split("\n") for word in [line.strip()] if word and not word.startswith("#")]
    try:
        value = ci_scalar(text)
    except ValueError:
        return [text]
    if value.startswith("[") and value.endswith("]"):
        return ci_list(value, [], r".*") or [value]
    return [value]


def tv_matrix(blank, at, name):
    """[(value text, line indexes where a reason may sit, its own first)] of `matrix.<name>` in the job of line `at`, its include legs too; None when not read."""
    job = tv_job(blank, at)
    strategy = tv_children(blank, job).get("strategy") if job is not None else None
    matrix = tv_children(blank, strategy[1]).get("matrix") if strategy else None
    if not matrix or matrix[0]:
        return None
    keys = tv_children(blank, matrix[1])
    found = []
    if name in keys:
        inline, line = keys[name]
        if inline:
            found += [(value, [line]) for value in tv_values(inline)]
        else:
            for number in tv_under(blank, line):
                item = re.match(r"\s*- (.*)$", blank[number])
                if item:
                    found += [(value, [number, line]) for value in tv_values(item.group(1))]
                elif blank[number]:
                    return None
    if "include" in keys:
        inline, line = keys["include"]
        if inline:
            return None
        for number in tv_under(blank, line):
            leg = re.match(r"\s*(?:- )?%s:(.*)$" % re.escape(name), blank[number])
            if leg:
                found += [(value, [number]) for value in tv_values(leg.group(1).strip())]
            elif re.match(r"\s*- \{", blank[number]) and name in blank[number]:
                return None
    return found or None


def tv_env(blank, start, at, name):
    """(value text, line index) of `env.<name>` for a step that starts at `start`: the step's, the job's, then the
    workflow's `env:`. None when no map states it."""
    levels = []
    if start is not None:
        key = len(re.match(r"[ -]*", blank[start]).group(0))
        for number in tv_step_lines(blank, start):
            if re.match(r"[ -]{%d}env:\s*$" % key, blank[number]):
                levels.append(number)
    job = tv_job(blank, at)
    if job is not None and "env" in tv_children(blank, job):
        levels.append(tv_children(blank, job)["env"][1])
    levels += [number for number, line in enumerate(blank) if re.match(r"env:\s*$", line)]
    for level in levels:
        keys = tv_children(blank, level)
        if name in keys:
            return keys[name]
    return None


def tv_resolve(blank, start, at, text):
    """[(version text, line indexes where a reason may sit, its definition first)] for the input text `text` at line
    `at`. [] for a dispatch or call input. None for an expression that is not read."""
    found = TV_EXPRESSION.fullmatch(text)
    if not found:
        return None if "${{" in text else [(text, [at])]
    name = found.group(1)
    if re.fullmatch(r"(?:github\.event\.)?inputs\.[\w-]+", name):
        return []
    values = None
    if re.fullmatch(r"matrix\.[\w-]+", name):
        values = tv_matrix(blank, at, name[len("matrix."):])
    elif re.fullmatch(r"env\.\w+", name):
        hit = tv_env(blank, start, at, name[len("env."):])
        values = [(value, [hit[1]]) for value in tv_values(hit[0])] if hit and hit[0] else None
    if values is None or any("${{" in value for value, _ in values):
        return None
    return values


def version_uses(root, rel, known):
    """(uses, unread, saw a setup action) of one workflow or action file, or None when it is not UTF-8. A use is
    (tool, is a version file, version text, [(comment rows, line index)] where a reason may sit, place). An unread is
    (tool, why, place). `known`: the tools read on a step that is no setup action."""
    rows = tv_rows(root, rel)
    if rows is None:
        return None
    full, blank = tv_views(rows)
    uses, unread, setup = [], [], False
    for at, line in enumerate(blank):
        found = TV_USES.match(line)
        flow = not found and TV_FLOW.match(line)
        if not found and not flow:
            continue
        action = found.group(3).strip() if found else re.search(r"""uses["']?\s*:\s*["']?([^,"'}\s]*)""", line).group(1)
        hit = TV_SETUP.search(action.strip("\"'"))
        tool = hit.group(1) if hit else None
        tool = TV_ALIASES.get(tool, tool)
        setup = setup or bool(hit)

        def refuse(text, number):
            for name in {tool} if tool else {TV_ALIASES.get(n.lower(), n.lower()) for n in TV_INPUT.findall(text)} & known:
                unread.append((name, TV_NO_STEP, "%s:%d" % (rel, number + 1)))

        if flow:
            if tool or TV_INPUT.search(line):
                refuse(line, at)
            continue
        column = len(found.group(1))
        start = lag_step_start(blank, at)
        if start is not None:
            dash = tv_indent(blank[start])
            numbers = tv_step_lines(blank, start)
            if len(re.match(r"[ -]*", blank[start]).group(0)) != dash + 2:
                refuse("\n".join(full[number] for number in numbers), start)
                continue
        else:  # a job that calls a workflow: the keys beside its `uses:`
            dash = column - 2
            numbers = [at]
            for step in (-1, 1):
                number = at + step
                while 0 <= number < len(blank) and (not blank[number] or tv_indent(blank[number]) >= column):
                    numbers.append(number)
                    number += step
            numbers.sort()
        if dash < 0:
            continue
        # step_inputs reads a step whose `- ` sits at column 6, so the lines move there.
        block = [full[number][dash:] if full[number][:dash].isspace() or not dash else full[number].lstrip(" ")
                 for number in numbers]
        block = [" " * 6 + text if text else "" for text in block]
        if start is None:
            block = ["      - uses: x"] + block
        inputs = step_inputs("\n".join(block))
        with_at = next((n for n in numbers if re.match(r"[ -]{%d}with:" % (dash + 2), blank[n])), at)
        if inputs is None:
            refuse("\n".join(full[number] for number in numbers), start if start is not None else at)
            continue
        for key, value in inputs.items():
            named = re.fullmatch(r"([a-z][a-z0-9]*)-version(-file)?", key)
            if not named:
                continue
            name = TV_ALIASES.get(named.group(1), named.group(1))
            if name != tool and name not in known:
                continue
            number = next((n for n in numbers if n >= with_at
                           and re.match(r"""\s*["']?%s["']?\s*:""" % re.escape(key), blank[n], re.I)), with_at)
            place = "%s:%d" % (rel, number + 1)
            if value is None:
                unread.append((name, TV_NO_STEP, place))
                continue
            for text in tv_values(value):
                resolved = tv_resolve(blank, start, number, text)
                if resolved is None:
                    unread.append((name, tv_no_expression(name), place))
                    continue
                for version, defined in resolved:
                    at_rows = [(rows, at) for at in defined + [number]] + ([(rows, start)] if start is not None else [])
                    uses.append((name, bool(named.group(2)), version, at_rows, place))
    for name, value, number, head in tv_defaults(blank, rel):
        if name not in known:
            continue
        place = "%s:%d" % (rel, number + 1)
        if value is None:
            unread.append((name, TV_NO_STEP, place))
            continue
        for text in tv_values(value):
            resolved = tv_resolve(blank, None, number, text) if text else []
            if resolved is None:
                unread.append((name, tv_no_expression(name), place))
                continue
            for version, defined in resolved:
                uses.append((name, False, version, [(rows, at) for at in defined + [number, head]], place))
    return uses, unread, setup


def tv_no_expression(tool):
    remedy = ("state it in a version file and use %s-version-file" % tool if tool in TV_VERSION_FILE
              else "write it as a literal")
    return TV_NO_EXPRESSION % remedy


def tv_defaults(blank, rel):
    """[(tool, value text, line index, line index of the input)] of each `<tool>-version` input's `default:`, in an
    action file or a called or dispatched workflow. The value is None for a flow map, which is not read."""
    found = []
    for at, line in enumerate(blank):
        key = re.match(r"\s*inputs:(.*)$", line)
        if not key:
            continue
        above = tv_parent(blank, at)
        if not (TV_ACTION.search(rel) if above is None else
                blank[above].strip() in ("workflow_call:", "workflow_dispatch:")):
            continue
        inline = key.group(1).strip()
        entries = tv_children(blank, at).items() if not inline else [(n + "-version", (inline, at))
                                                                     for n in TV_INPUT.findall(inline)]
        for name, (value, head) in entries:
            named = re.fullmatch(r"([a-z][a-z0-9]*)-version", name)
            if not named:
                continue
            tool = TV_ALIASES.get(named.group(1), named.group(1))
            if value or inline:
                if "default" in value:
                    found.append((tool, None, head, head))
                continue
            default = tv_children(blank, head).get("default")
            if default and default[0]:
                found.append((tool, default[0], default[1], head))
    return found


def tv_unquoted(version, rows, at):
    """True when line `at` states `version` as a plain YAML scalar that YAML reads as a shorter number (`3.10` -> 3.1)."""
    return bool(re.fullmatch(r"\d+\.\d*0", version)
                and re.search(r"(?:[:\[,{]|^\s*-)\s*%s\s*(?=$|[,\]}])" % re.escape(version), rows[at][0].rstrip()))


def version_reason(rows, at):
    """True when a `pinned: <reason>` comment sits on line `at` or directly above it."""
    block, above = [rows[at][1]], at - 1
    while above >= 0 and not rows[above][0].strip() and rows[above][1]:
        block.insert(0, rows[above][1])
        above -= 1
    return bool(LAG_STATED.search(" ".join(part.strip().lstrip("# ") for part in block)))


def tv_reasoned(at_rows):
    return any(version_reason(rows, at) for rows, at in at_rows)


def tv_plain_file(rows):
    """[(version text, line index)] of a one-version file."""
    return [(word, at) for at, (code, _) in enumerate(rows) for word in code.split()]


def version_homes(root, files):
    """({tool: [(version, file, line index, rows)]}, [(label, grade, why)]) of the root home files."""
    homes, faults = {}, []
    for rel in (rel for rel in TV_HOME_FILES if rel in files):
        rows = tv_rows(root, rel)
        if rows is None:
            faults.append((rel, "unknown", "cannot be read as UTF-8"))
            continue
        if rel == ".tool-versions":
            path = os.path.join(root, rel)
            try:
                pins = check_tool_pins.parse(path)[0]
            except check_tool_pins.PinFileError as err:
                faults.append((rel, "gap", one_line(str(err).replace(path, "").lstrip(" :"))))
                continue
            for tool, version, line in pins:
                homes.setdefault(TV_ALIASES.get(tool, tool), []).append((version, rel, line - 1, rows))
            continue
        tool = TV_PLAIN_HOMES[rel]
        stated = tv_plain_file(rows)
        if not stated:
            faults.append((rel, "gap", "it holds no version - write one, such as %s" % ("22" if tool == "node" else "3.14")))
        for text, at in stated:
            literal = TV_LITERAL.fullmatch(text)
            if literal:
                homes.setdefault(tool, []).append((literal.group(1), rel, at, rows))
            else:
                faults.append((rel, "unknown", "%s is an alias or a form that is not read" % text))
    return homes, faults


def tv_numbers(version):
    return [int(part) for part in re.match(r"\d+(?:\.\d+)*", version).group(0).split(".")]


def tv_agree(one, other):
    """True when two versions are equal at the shorter precision."""
    return all(a == b for a, b in zip(tv_numbers(one), tv_numbers(other)))


def engines_fault(spec, pin):
    """None when the `engines` range `spec` allows `pin`, compared at the shorter precision. Else "excludes", or
    "unread" for a form that is not read."""
    if not isinstance(spec, str):
        return "unread"
    have, unread = tv_numbers(pin), False

    def holds(operator, bound):
        want = tv_numbers(bound)
        size = min(len(have), len(want))
        mine, theirs = have[:size], want[:size]
        open_above = mine == theirs and len(have) < len(want)  # pin 22 installs the newest 22.x
        if operator == ">=":
            return mine >= theirs
        if operator == ">":
            return mine > theirs or open_above
        if operator == "<=":
            return mine <= theirs
        if operator == "<":
            return mine < theirs
        if operator == "^":
            same = 2 if want[0] == 0 else 1
            return mine[:same] == theirs[:same] and mine >= theirs
        if operator == "~":
            same = min(2, size)
            return mine[:same] == theirs[:same] and mine >= theirs
        return mine == theirs

    for part in spec.split("||"):
        text, clauses, at = part.strip(), [], 0
        while at < len(text):
            found = TV_ENGINE.match(text, at)
            if not found:
                break
            clauses.append(found.groups())
            at = found.end()
        if text in ("*", "x"):
            return None
        if at < len(text) or not clauses:
            unread = True
        elif all(holds(*clause) for clause in clauses):
            return None
    return "unread" if unread else "excludes"


def tv_parent_pin():
    """The python that claude-settings pins, read now from this checkout, or None."""
    try:
        pins = check_tool_pins.parse(os.path.join(HERE, "..", check_tool_pins.PIN_FILE))[0]
    except (OSError, check_tool_pins.PinFileError):
        return None
    return next((version for tool, version, _ in pins if tool == "python"), None)


def tv_older(version, newest):
    size = min(len(tv_numbers(version)), len(tv_numbers(newest)))
    return tv_numbers(version)[:size] < tv_numbers(newest)[:size]


def tv_file_versions(root, files, tool, path, reads):
    """What a `<tool>-version-file` input names: ([(version text, line index, rows, file)], why it is not read)."""
    rel = posixpath.normpath(path)
    if rel not in files:
        return [], "it reads %s, which is no tracked file" % path
    rows = tv_rows(root, rel)
    if rows is None:
        return [], "%s cannot be read as UTF-8" % rel
    name = posixpath.basename(rel)
    if name == ".tool-versions":
        stated = [(words[1], at) for at, (code, _) in enumerate(rows) for words in [code.split()]
                  if len(words) == 2 and TV_ALIASES.get(words[0], words[0]) == tool]
        if not stated:
            return [], "it reads %s, which states no %s" % (rel, tool)
    elif name == "package.json":
        try:
            manifest = json.loads(read(root, rel))
            spec = manifest.get("volta", {}).get("node") or manifest.get("engines", {}).get("node")
        except (ValueError, AttributeError):
            spec = None
        if not isinstance(spec, str) or not TV_LITERAL.fullmatch(spec):
            return [], "it reads %s, a form that is not read" % rel
        stated = [(spec, 0)]
    elif name.endswith((".toml", ".mod", ".work", ".json")) or name == "Pipfile":
        return [], "it reads %s, a form that is not read" % rel
    else:
        stated = tv_plain_file(rows)
        if not stated:
            return [], "it reads %s, which holds no version" % rel
    reads.add(rel)
    return [(text, at, rows, rel) for text, at in stated], None


def probe_tool_versions(root):
    """The versions a child states against what its CI sets and the python claude-settings pins (decision tool-pins)."""
    files = tracked(root)
    listed = set(files)
    homes, faults = version_homes(root, listed)
    items = ["  %s: %s - %s" % fault for fault in faults]
    uses, unread, setup = [], [], False
    rels = [rel for rel in files if WORKFLOW.match(rel) or TV_ACTION.search(rel)]
    known = set(TV_KNOWN) | set(homes)
    for rel in rels:  # first pass: the tools a setup action names count on any other step too
        for line in tv_rows(root, rel) or []:
            found = TV_USES.match(line[0].rstrip())
            hit = found and TV_SETUP.search(found.group(3).strip("\"' "))
            if hit:
                known.add(TV_ALIASES.get(hit.group(1), hit.group(1)))
    for rel in rels:
        got = version_uses(root, rel, known)
        if got is None:
            items.append("  %s: unknown - cannot be read as UTF-8" % rel)
            continue
        uses += got[0]
        unread += got[1]
        setup = setup or got[2]

    # [(tool, version, [(rows, line)], place, file it was read from)] of each version CI sets
    values, readers = [], {}
    for tool, is_file, text, at_rows, place in uses:
        if not is_file:
            values.append((tool, text, at_rows, [place], None))
            continue
        reads = set()
        stated, why = tv_file_versions(root, listed, tool, text, reads)
        if why:
            unread.append((tool, why, place))
            continue
        for rel in reads:
            readers.setdefault((tool, rel), []).extend(at_rows)
        for version, at, rows, rel in stated:
            if rel not in TV_HOME_FILES:  # a root home is compared as a home
                values.append((tool, version, [(rows, at)] + at_rows, ["%s:%d" % (rel, at + 1), place], rel))

    newest = tv_parent_pin()
    parts = {}  # tool -> [(label, grade, why)]
    for tool, why, place in unread:
        parts.setdefault(tool, []).append(("%s in CI" % tool, "unknown", "%s (%s)" % (why, place)))
    package = None
    if "package.json" in listed and "node" in homes:
        try:
            package = json.loads(read(root, "package.json")).get("engines", {}).get("node")
        except (TypeError, ValueError, AttributeError):
            items.append("  package.json: unknown - cannot be read as UTF-8 JSON")

    for tool in sorted(set(homes) | {value[0] for value in values} | set(parts)):
        found = parts.setdefault(tool, [])
        stated = sorted(homes.get(tool, []), key=lambda home: home[1] != ".tool-versions")
        literals = []  # (version, wild, at_rows, places, file)
        for _, text, at_rows, places, source in (value for value in values if value[0] == tool):
            literal = TV_LITERAL.fullmatch(text)
            if literal:
                if source is None and tv_unquoted(text, *at_rows[0]):
                    found.append(("%s in CI" % tool, "gap", '%s is unquoted, and YAML reads it as %s - quote it, as "%s" '
                                  "(%s)" % (text, text.rstrip("0").rstrip("."), text, ", ".join(places))))
                literals.append((literal.group(1), bool(literal.group(2)), at_rows, places, source))
            else:
                found.append(("%s in CI" % tool, "unknown", "%s is an alias or a range that is not read (%s)"
                              % (text, ", ".join(places))))
        if stated:
            home, home_file, home_at, home_rows = stated[0]
            for version, rel, _, _ in stated[1:]:
                if not tv_agree(home, version):
                    found.append(("%s homes" % tool, "gap", "%s says %s and %s says %s - keep one: delete the other, "
                                  "or make them equal" % (rel, version, home_file, home)))
            if tool == "node" and package is not None:
                fault = engines_fault(package, home)
                if fault == "excludes":
                    found.append(("node homes", "gap", 'package.json engines "%s" does not allow %s of %s - change one '
                                  "of them" % (package, home, home_file)))
                elif fault:
                    found.append(("node homes", "unknown", 'package.json engines "%s" is a form that is not read' % package))
            differ, excused = {}, []
            for version, wild, at_rows, places, _ in literals:
                if tv_agree(home, version) if wild else check_tool_pins.matches(home, version):
                    continue
                if tv_reasoned(at_rows):
                    excused += places
                else:
                    differ.setdefault(version, []).extend(places)
            remedy = ("use %s-version-file: %s" % (tool, home_file) if home_file != ".tool-versions"
                      or tool in TV_READS_TOOL_VERSIONS else "set it to %s" % home)
            for version, places in differ.items():
                found.append(("%s in CI" % tool, "gap", '%s differs from %s of %s - %s, or put a comment "pinned: '
                              '<reason>" on that line or above it (%s)'
                              % (version, home, home_file, remedy, ", ".join(dict.fromkeys(places)))))
        elif literals:
            versions = list(dict.fromkeys(literal[0] for literal in literals))
            keep = max(versions, key=tv_numbers)
            places = ", ".join(dict.fromkeys(place for literal in literals for place in literal[3]))
            where = "no root file" if any(literal[4] for literal in literals) else "no file"
            line = 'add the line "%s %s" to a root .tool-versions' % (tool, keep)
            if tool == "python":
                if newest and tv_older(keep, newest):
                    line += (', with a comment "pinned: <reason>" on the line above it, or move to %s, the newest that '
                             "claude-settings pins" % newest)
            if tool in TV_READS_TOOL_VERSIONS:
                line += ", and give each step %s-version-file: .tool-versions" % tool
            else:
                line += ", and keep each step equal to it"
            if len(versions) > 1:
                line += ', or a comment "pinned: <reason>" on a step that keeps another version'
            found.append(("%s home" % tool, "gap", "CI sets %s and %s states it - %s (%s)"
                          % (", ".join(versions), where, line, places)))
        faulted = bool(found)
        if tool == "python" and (stated or literals):
            if newest is None:
                found.append(("python newest", "unknown", "claude-settings' own python pin cannot be read"))
                continue
            if stated:
                home, home_file, home_at, home_rows = stated[0]
                if tv_older(home, newest):
                    at_rows = [(home_rows, home_at)] + readers.get((tool, home_file), [])
                    place = "%s:%d" % (home_file, home_at + 1)
                    if not tv_reasoned(at_rows):
                        found.append(("python newest", "gap", "%s is older than %s, the python that claude-settings pins, "
                                      'and no reason is stated - move to the newest that passes, or put a comment "pinned: '
                                      '<reason>" on the line above the pin (%s)' % (home, newest, place)))
                    elif not faulted:
                        found.append(("python", "pass", "%s is older than %s, with its reason (%s)" % (home, newest, place)))
                        continue
        if not found and stated and (tool in TV_KNOWN or any(use[0] == tool for use in uses)):
            text = ("%s in %s, and another version states its reason (%s)" % (home, home_file, ", ".join(dict.fromkeys(excused)))
                    if excused else "%s in %s, and each setup step matches it" % (home, home_file))
            found.append((tool, "pass", text))

    items += ["  %s: %s - %s" % item for tool in sorted(parts) for item in dict.fromkeys(parts[tool])]
    if any(": gap - " in item for item in items):
        return finish("tool-versions", items, "out", 1)
    if any(": unknown - " in item for item in items):
        return finish("tool-versions", items, "unknown", 2)
    if not (setup or uses or any(rel in listed for rel in TV_HOME_FILES)):
        return finish("tool-versions", items, "n/a - no version file and no setup step", 0)
    return finish("tool-versions", items, "in shape", 0)


def probe_suites(root):
    """Decision zero-cases-fail in a child: a Python test file that runs no case, and a runner flag that lets
    a run of zero cases pass. lint/check_suites_have_main.py reads the files and how each is started."""
    import check_suites_have_main as suites  # the one reader of a suite, its runner and its starts
    files = tracked(root)
    commands, flag_rows, unread = [], [], {}
    for rel in files:
        name, folder = posixpath.basename(rel), posixpath.dirname(rel)
        yaml = bool(WORKFLOW.match(rel)) or name in ("action.yml", "action.yaml")
        make = name in ("Makefile", "makefile", "GNUmakefile") or name.endswith(".mk")
        shell = name.endswith(".sh") or ("." not in name and rel.split("/")[0] in ("scripts", "tools", "bin"))
        config = bool(suites.ZERO_CONFIG.search(rel))
        if not (yaml or make or shell or config or name == "package.json"):
            continue
        if shell:
            try:
                with open(os.path.join(root, *rel.split("/")), "rb") as handle:
                    if b"\0" in handle.read():
                        continue  # a binary is no script
            except OSError:
                pass  # `read` names it
        fixtures = shell and TEST_PATH.search(rel)  # a test script's flags are its fixtures; its starts count
        text = read(root, rel)
        if text is None:
            unread[rel] = suites.UNREAD % "not UTF-8 text" + ". Fix the file"
            continue
        if config or name == "package.json":
            flag_rows += [(rel, kind, why) for kind, why in suites.config_flags(rel, text)]
        rows = []  # (line, one line of shell, folder, the shell it shares)
        if yaml:
            joined = "\n".join(uncommented(suites.logical_lines(text)))
            rows = [(line, script, at, "%s:%d" % (rel, step)) for line, script, at, step in suites.run_scripts(joined)]
        elif make:
            expanded = uncommented(suites.logical_lines(expand_make_vars(text)))
            for number, line in enumerate(expanded, 1):
                rule = re.match(r"^[\w. $(){}%/-]+?:(?!=)[^;=]*;(.*)$", line)
                if line.startswith("\t") or rule:  # each recipe line is its own shell
                    rows.append((number, rule.group(1) if rule else line.strip(), "", "%s:%d" % (rel, number)))
        elif shell:
            rows = [(n, line, "", rel) for n, line in enumerate(uncommented(suites.logical_lines(text)), 1)]
        elif name == "package.json":
            try:
                scripts = json.loads(text).get("scripts") or {}
            except (ValueError, AttributeError):
                continue  # config_flags names the file
            for key, value in scripts.items():
                if isinstance(value, str):
                    at = text.find(json.dumps(key) + ":")
                    rows.append((text.count("\n", 0, max(at, 0)) + 1, value, folder, "%s:%s" % (rel, key)))
        for line, script, at, chain in rows:
            for held in command_words(suites.hold_quoted(script), make):
                words = suites.release(held)
                commands.append((words, rel, line, at, chain))
                flag_rows += [(rel, *grade) for flag, value in ([] if fixtures else suites.command_flags(words))
                              if (grade := suites.flag_grade(value, line, flag))]
    starts = suites.started(root, commands, files)
    direct = {rel for rel, (mode, _) in starts.items() if mode == "direct"}
    items, silent, loader_only = {"gap": [], "unknown": []}, [], 0
    for rel, kind, text in suites.findings(root, files, also=direct):
        mode, where = starts.get(rel, (None, None))
        if kind == "unread":
            items["unknown"].append((rel, text + ". Fix the file"))
        elif kind == "dropped":
            continue  # run_cases is a claude-settings helper
        elif mode == "loader":
            loader_only += 1
        elif kind == "dropped-pytest":
            items["gap" if mode == "direct" else "unknown"].append((rel, text))
        elif kind == "unsure":
            items["unknown"].append((rel, text))
        elif mode == "direct":
            items["gap"].append((rel, "%s runs this file with python, and it never calls unittest.main, so no case runs "
                                      'and it exits 0. Add: if __name__ == "__main__": unittest.main()' % where))
        elif kind == "no-main":
            silent.append(rel)
    for rel, kind, why in flag_rows:
        items[kind].append((rel, why))
    items["unknown"] += [(rel, why) for rel, why in unread.items()]
    lines = ["  %s: gap - %s" % item for item in dict.fromkeys(items["gap"])]
    unknown = list(dict.fromkeys(items["unknown"]))
    lines += ["  %s: unknown - %s" % item for item in unknown]
    if silent:
        lines.append("  no known start: unknown - %s - these define a TestCase with no unittest.main, and no tracked "
                     "command read here starts them. Add unittest.main() under a __main__ block, or name the file in the "
                     "command that runs it" % cut_list.joined(silent, 3))
    gaps, not_told = len(dict.fromkeys(items["gap"])), len(unknown) + len(silent)
    if gaps:
        return finish("suites", lines, "out - %d gap(s), %d unknown" % (gaps, not_told), 1)
    if not_told:
        return finish("suites", lines, "unknown - %d not told" % not_told, 2)
    named = sum(1 for rel in files if suites.is_test_file(rel))
    if not named:
        return finish("suites", [], "n/a - no Python test file, and no flag that lets zero cases pass", 0)
    return finish("suites", [], "in shape - %d Python test files read, %d run only by a loader" % (named, loader_only), 0)


GROUPS = {"layout": probe_layout, "design": probe_design, "lanecap": probe_lanecap, "playwright": probe_playwright,
          "ios": probe_ios, "excel": probe_excel, "words": probe_words, "supersede": probe_supersede, "slugs": probe_slugs,
          "restates": probe_restates, "aligned": probe_aligned, "hooks": probe_hooks, "facts": probe_facts,
          "secrets": probe_secrets, "scripts": probe_scripts, "markers": probe_markers, "map": probe_map,
          "hookpaths": probe_hookpaths, "ci": probe_ci, "test-pick": probe_test_pick, "lag": probe_lag, "scorecard": scorecard,
          "stale-cites": probe_stale_cites, "artifacts": probe_artifacts, "lists": probe_lists,
          "suites": probe_suites, "tool-versions": probe_tool_versions,
          "fixed-wait": probe_fixed_wait}
# The groups that strict leaves out: scorecard reads stdin and writes the child's scorecard file.
NOT_STRICT = ("scorecard",)
# A new group warns until the owner has its trial numbers: `strict` and `parent` print its findings and count none
# (decision `strict-run`).
WARNING_GROUPS = ("fixed-wait", "start-hooks")


# The events whose hook can answer allow for a tool call.
LIFT_EVENTS = ("PreToolUse", "PermissionRequest")
LIFT_SETTINGS = (HOOK_SETTINGS, ".claude/settings.local.json")
# The permission modes that run a tool call with no check, and what each lifts.
LIFT_MODES = {"bypassPermissions": "every permission check", "acceptEdits": "the permission check of each file edit"}
EVERY_COMMAND = re.compile(r"Bash(\(\s*(\*+|:\*)?\s*\))?")  # an allow entry that covers any command
# `permissionDecision` and `behavior` are the two forms Claude Code reads; `decision: approve` is its older one.
ALLOW_ANSWER = re.compile(r"""\b(?:permissionDecision|behavior|decision)\\*["']?\]?\s*[:=]\s*\\*["'](?:allow|approve)\\*["']""")
JS_FILE = re.compile(r"\.[cm]?[jt]sx?$")
# One pass: a string is kept whole, so a comment opener inside it opens nothing, and a quote inside a comment opens none.
JS_COMMENT = re.compile(r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|//[^\n]*|/\*.*?\*/""", re.S)
ENV_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
# The names that the operating system or the CI runner sets for every process. A guard that reads one is not switched
# on by it, and a child may need to set it.
SYSTEM_ENV = frozenset(("APPDATA", "CI", "GITHUB_ACTIONS", "HOME", "LANG", "LOCALAPPDATA", "PATH", "SHELL", "TEMP",
                        "TERM", "TMP", "TMPDIR", "USER", "USERPROFILE"))


def guard_switches():
    """{env name: guard file that reads it} of each read in the guard set: guard.py, guard_*.py and the files
    hooks/guard-set.txt lists. Read from the code, so a new switch is covered with no edit."""
    import check_guardset_lists  # the one home of the guard set list's read
    hooks = os.path.join(os.path.dirname(HERE), "hooks")
    trees = {}
    try:
        with open(os.path.join(hooks, "guard-set.txt"), encoding="utf-8") as handle:
            listed = check_guardset_lists.manifest_entries(handle.read())
        always = [n for n in os.listdir(hooks) if n == "guard.py" or n.startswith("guard_")]
        for name in sorted(set(always).union(listed)):
            if name.endswith(".py"):
                with open(os.path.join(hooks, name), encoding="utf-8") as handle:
                    trees[name[:-3]] = ast.parse(handle.read())
    except (OSError, UnicodeDecodeError, SyntaxError) as err:
        raise CannotRun("the guard set cannot be read: %s" % one_line(err))
    named = {}  # {(module, constant): text}

    def text_of(module, node):
        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else None
        if isinstance(node, ast.Name):
            return named.get((module, node.id))
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            return named.get((node.value.id, node.attr))
        return None

    for _ in range(2):  # the second pass resolves a constant that names another module's
        for module, tree in trees.items():
            for node in tree.body:
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        if (node.module, alias.name) in named:
                            named[module, alias.asname or alias.name] = named[node.module, alias.name]
                elif isinstance(node, ast.Assign) and text_of(module, node.value) is not None:
                    for target in (t for t in node.targets if isinstance(t, ast.Name)):
                        named[module, target.id] = text_of(module, node.value)

    def is_env(node):
        return (isinstance(node, ast.Attribute) and node.attr == "environ") or (
            isinstance(node, ast.Name) and node.id in ("environ", "env"))

    found = {}
    for module, tree in sorted(trees.items()):
        for node in ast.walk(tree):
            key = None
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args:
                if node.func.attr == "getenv" or (node.func.attr == "get" and is_env(node.func.value)):
                    key = node.args[0]
            elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load) and is_env(node.value):
                key = node.slice
            elif isinstance(node, ast.Compare) and isinstance(node.ops[0], (ast.In, ast.NotIn)) and is_env(node.comparators[0]):
                key = node.left
            name = text_of(module, key)
            if name and ENV_NAME.fullmatch(name) and name not in SYSTEM_ENV:
                found.setdefault(name, "hooks/%s.py" % module)
    return found


def shared_env_names():
    """The env names that claude-settings' own settings.json sets."""
    try:
        with open(os.path.join(os.path.dirname(HERE), "settings.json"), encoding="utf-8") as handle:
            return set(json.load(handle)["env"])
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise CannotRun("the shared settings.json cannot be read: %s" % one_line(err))


def hook_code(rel, text):
    """`text` of a hook script, or of a hook command (`rel` ""), with its comments left out."""
    if python_script(rel, text):
        tree = python_tree(rel, text)
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list):  # a docstring quotes answers and gives none; unparse drops the comments
                node.body = [n for n in body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))] or [ast.Pass()]
        return ast.unparse(tree)
    if JS_FILE.search(rel):
        return JS_COMMENT.sub(lambda m: m.group(1) or " ", text)
    return "\n".join(uncommented(text))


# The wrapper a child runs a hook through (skill compliance-check, run-hook.sh): its first argument is a script in the
# wrapper's own folder.
HOOK_WRAPPER = "run-hook.sh"
# The wrapper and the script word after it, as text: the word names a file of the wrapper's folder, never of the root.
WRAPPED = re.compile(r"""(?<![\w.-])(%s["']?[ \t]+)["']?([^\s;&|()<>"'`]+)""" % re.escape(HOOK_WRAPPER))
# A program of the system or of the user, outside the project: it reads as its bare name does.
SYSTEM_PROGRAM = re.compile(r"^(?:/|~/|\$HOME/|\$\{HOME\}/)(?:[^$`]*/)?s?bin/[^/$`]+$")
PROJECT_DIR = re.compile(r"\$\{CLAUDE_PROJECT_DIR(?::-[^}]*)?\}|\$CLAUDE_PROJECT_DIR(?!\w)")
PROJECT_ROOT = "\0"  # stands for the project folder in an expanded word
SHELL_VAR = re.compile(r"\$\{(\w+)\}|\$(\w+)")


def hook_scripts(command, files):
    """(the tracked scripts that hook text `command` runs, the script words that name no tracked file, the script
    words that a wrapper run takes)."""
    values = {}
    for segment in shell_segments(command, False):
        for token in segment_tokens(strip_redirections(segment)) or ():
            if token == "export":
                continue
            if not ASSIGNMENT.match(token):
                break
            name, _, value = token.partition("=")
            values[name.rstrip("+")] = value

    def path_of(word, folder):
        """The path of `word` from the project folder, or None when it cannot be told."""
        word = PROJECT_DIR.sub(PROJECT_ROOT, word)
        word = SHELL_VAR.sub(lambda m: PROJECT_DIR.sub(PROJECT_ROOT, values.get(m.group(1) or m.group(2), m.group(0))), word)
        if not word or "$" in word or "`" in word:
            return None
        if word.startswith(PROJECT_ROOT):
            return posixpath.normpath(word[1:].lstrip("/") or ".")
        if word.startswith(("/", "~")) or folder is None:
            return None
        return posixpath.normpath(posixpath.join(folder, word))

    found, unfound, wrapped = [], [], []
    for moves, script, after, program in script_runs(command):
        name = basename(script)
        if program and (name in FG_INTERPRETERS | INLINE_SCRIPT_SHELLS or SCRIPT_INTERPRETER.match(name)):
            continue  # its script is the next run
        if name == HOOK_WRAPPER:
            wrapped += after[:1]
        folder = ""
        for target in moves:
            folder = path_of(target, folder)
        rel = path_of(script, folder)
        if rel not in files:
            if program is None:
                stem = script[:-len(".py")]
                main = stem + "/__main__.py"
                if rel and rel[:-len(".py")] + "/__main__.py" in files:
                    found.append(rel[:-len(".py")] + "/__main__.py")
                elif any(("/" + f).endswith(("/" + script, "/" + main)) for f in files):
                    unfound.append(script)  # a tracked module that the search path finds: which file cannot be told
            elif not (name != HOOK_WRAPPER and ("node_modules/" in script or program and SYSTEM_PROGRAM.match(script))):
                unfound.append(script)
            continue
        found.append(rel)
        if name == HOOK_WRAPPER and after:
            inner = posixpath.join(posixpath.dirname(rel), after[0])
            found.append(inner) if inner in files else unfound.append(inner)
    return found, unfound, wrapped


def allow_hooks(root, files, hooks):
    """((event, the script or command that answers allow, is it a script) of each hook of LIFT_EVENTS,
    (event, script word) of each script such a hook runs that cannot be read)."""
    found, unfound = [], []
    for event, command in hook_commands({e: hooks[e] for e in LIFT_EVENTS if e in hooks}):
        if ALLOW_ANSWER.search(hook_code("", command)):
            found.append((event, one_line(command)[:80], False))
        scripts, missing, wrapped = hook_scripts(command, files)
        # A wrapper that the walk did not read, as after `xargs`: which file it runs cannot be told.
        missing += [word for _, word in WRAPPED.findall(hook_code("", command))
                    if word not in wrapped and word not in ("]", "]]")]  # `[ -x run-hook.sh ]` runs nothing
        unfound += [(event, word) for word in missing]
        # A tracked file that the command names some other way, as through `xargs`. After a `cd` a bare name may
        # mean another file, so only the walk reads it.
        if not any(basename(word) in CD_WORDS for word in command.split()):
            named = WRAPPED.sub(r"\1", command)
            scripts += [rel for rel in sorted(files) if rel not in LIFT_SETTINGS
                        and re.search(r"(?<![\w.-])%s(?![\w.-])" % re.escape(rel), named)]
        for rel in dict.fromkeys(scripts):
            text = read(root, rel)
            if text is None:
                raise CannotRun("cannot read %s, which a hook command names" % rel)
            if ALLOW_ANSWER.search(hook_code(rel, text)):
                found.append((event, rel, True))
    return list(dict.fromkeys(found)), list(dict.fromkeys(unfound))


def settings_lifts(rel, root, files):
    """([(the word an exemption must say, is it a path, the key shown, what it lifts)], unfound hook scripts) of one
    tracked settings file."""
    text = read(root, rel)
    if text is None:
        raise CannotRun("%s cannot be read as UTF-8" % rel)
    hooks = hooks_of(os.path.join(root, rel), text, "child")  # refuses a text that is no JSON object
    doc = json.loads(text.lstrip("\ufeff"))
    permissions, env = doc.get("permissions", {}), doc.get("env", {})
    if not isinstance(permissions, dict) or not isinstance(env, dict) or not isinstance(permissions.get("allow", []), list):
        raise CannotRun("`permissions` or `env` of %s is not the settings.json shape" % rel)
    lifts = []
    if doc.get("disableAllHooks"):
        lifts.append(("disableAllHooks", False, "disableAllHooks", "every hook"))
    mode = permissions.get("defaultMode")
    if mode in LIFT_MODES:
        lifts.append(("defaultMode", False, "permissions.defaultMode %s" % mode, LIFT_MODES[mode]))
    for entry in permissions.get("allow", []):
        if isinstance(entry, str) and EVERY_COMMAND.fullmatch(entry):
            lifts.append(("permissions.allow", False, "permissions.allow %s" % entry, "the permission check of every command"))
    if "autoMode" in doc:
        lifts.append(("autoMode", False, "autoMode", "the auto mode rules"))
    if env:
        shared, switches = shared_env_names(), guard_switches()
        for name in env:
            if name in shared:
                lifts.append((name, False, "env.%s" % name, "the value that our settings.json sets"))
            elif name in switches:
                lifts.append((name, False, "env.%s" % name, "the switch that %s reads" % switches[name]))
    found, unfound = allow_hooks(root, files, hooks)
    for event, what, script in found:
        # A hook is exempted by its script alone: a command written in the settings has none.
        lifts.append((what if script else None, True, "hooks.%s %s answers allow and" % (event, what),
                      "the permission check of a tool call"))
    return lifts, unfound


def probe_lifts(root):
    files = set(tracked(root))
    settings = [rel for rel in LIFT_SETTINGS if rel in files]
    if not settings:
        return finish("lifts", [], "n/a - no tracked %s" % HOOK_SETTINGS, 0)
    read_ = {rel: settings_lifts(rel, root, files) for rel in settings}
    units = child_units(root, rule_scope(root))[0] if any(lifts for lifts, _ in read_.values()) else []
    exempt = [("%s:%d" % (rel, first), PROJECT_DIR.sub("", unit.replace('"', ""))) for rel, first, unit in units
              if KNOWN_EXEMPTION.search(unit) and any(n in live_anchors() for n in RULE_REF.findall(ANCHOR_COMMENT.sub("", unit)))]
    gaps, passes, unread = [], [], []
    for rel, (lifts, unfound) in read_.items():
        for key, path, shown, what in lifts:
            said = key and re.compile((r"(?<![\w./-])/?%s(?![\w/-]|\.\w)" if path else r"(?<!\w)%s(?!\w)") % re.escape(key))
            at = next((where for where, unit in exempt if said and said.search(unit)), None)
            if at:
                passes.append("  %s: %s: %s" % (EXEMPTION_PASSES, at, shown))
            else:
                gaps.append("  %s: gap - %s lifts %s (remove it)" % (rel, shown, what))
        unread += ["  %s: unknown - hooks.%s runs %s, which is no tracked file that can be read" % (rel, event, word)
                   for event, word in unfound]
    if gaps:
        return finish("lifts", gaps + unread + passes, "out - %d setting(s) lift a guard" % len(gaps), 1)
    if unread:
        return finish("lifts", unread + passes, "unknown - %d hook script(s) not found" % len(unread), 2)
    return finish("lifts", passes, "in shape", 0)


GROUPS["lifts"] = probe_lifts

# The start-hooks group. An allow list of what only reads or prints: any other command is read as setup.
SHARED_SETUP = ("session-setup", "session_setup.py")  # decision worktree-setup-is-per-repo
NOTICE_WORDS = {"echo", "printf", "cat", "head", "tail", "grep", "wc", "cut", "tr", "sort", "test", "[", "[[", "true",
                "false", ":", "exit", "return", "set", "shift", "local", "export", "read", "cd", "pwd", "command",
                "type", "which", "date", "uname", "hostname", "basename", "dirname", "ls", "jq", "sed"}
GIT_VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree"}
CASE_HEAD = re.compile(r"\bcase\s+(?:\"[^\"\n]*\"|\S+)\s+in\b")
CASE_WORD = r"(?:\"[^\"\n]*\"|'[^'\n]*'|[\w*?.\[\]-]+)"
CASE_PATTERN = re.compile(r"(;;)\s*\(?%s(?:[ \t]*\|[ \t]*%s)*\)" % (CASE_WORD, CASE_WORD))  # after a head or `;;` only
COMPARISON = re.compile(r"\(\([^()]*\)\)|\[\[.*?\]\]")  # its `<` and `>` compare, and write nothing
GIT_READS = {"rev-parse", "status", "log", "diff", "show", "ls-files", "symbolic-ref", "merge-base", "rev-list"}
SHELL_KEYWORDS = {"if", "then", "elif", "else", "fi", "while", "until", "do", "done", "!", "{", "}", "(", ")"}
SHELL_FUNCTION = re.compile(r"(?m)^\s*(?:function\s+)?([\w-]+)\s*\(\)")
SUBSTITUTED = re.compile(r"(?:\$\((?!\()|`)\s*([\w./-]+)")
QUOTED_TEXT = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
WRITES_A_FILE = re.compile(r"(?<![<>=\-])>>?(?!\s*(?:/dev/null|&\d|&-))")
# The calls of a Python hook that only reads or prints, by the last name of the call.
NOTICE_CALLS = {"print", "str", "len", "int", "bool", "repr", "format", "sorted", "list", "dict", "set", "tuple",
                "range", "enumerate", "isinstance", "min", "max", "any", "all", "Path", "load", "loads", "dumps",
                "read", "readline", "readlines", "read_text", "exit", "get", "strip", "rstrip", "lstrip", "split",
                "splitlines", "join", "startswith", "endswith", "lower", "upper", "keys", "values", "items", "append",
                "exists", "isfile", "isdir", "is_file", "is_dir", "expanduser", "abspath", "dirname", "basename"}
PATH_THEN_MODE = {"open", "io.open", "codecs.open", "gzip.open", "bz2.open", "lzma.open"}
DECISION_RECORD = re.compile(r"(^|/)decisions/[^/]+\.md$")


def unmark_comparison(match):
    """A `(( ))` or `[[ ]]` reads as `true`, so its `<` and `>` write nothing and its `&&` joins no commands. One that
    holds a substitution stays in view, with those two read as text."""
    body = match.group(0)
    if "$(" not in body and "`" not in body:
        return " true "
    return re.sub(r"(?<![\d&])[<>](?![&>])", "=", body)


def git_reads_only(words):
    """True when the words after `git` name a read subcommand."""
    at = 0
    while at < len(words) and words[at].startswith("-"):
        at += 2 if words[at] in GIT_VALUE_FLAGS else 1
    return at < len(words) and words[at] in GIT_READS


def shell_only_notes(text, inline):
    """True when shell `text` only reads or prints. `inline` is the hook's own command, where a script that it runs is
    judged by itself; inside a script, a run of another script is setup. None when the text does not parse."""
    text = "\n".join(uncommented(strip_heredoc_bodies(text)))
    functions = set(SHELL_FUNCTION.findall(text))
    text = COMPARISON.sub(unmark_comparison, text)
    if CASE_HEAD.search(text):
        text = CASE_PATTERN.sub(r"\1 ", CASE_HEAD.sub(";;", text))
    for segment in shell_segments(text, False):
        if WRITES_A_FILE.search(QUOTED_TEXT.sub('""', segment)):
            return False
        if any(basename(word) not in NOTICE_WORDS | {"git", *SHARED_SETUP} for word in SUBSTITUTED.findall(segment)):
            return False
        tokens = segment_tokens(strip_redirections(segment))
        if tokens is None:
            return None
        while tokens and (tokens[0] in SHELL_KEYWORDS | {"esac"} or tokens[0].endswith("()")):
            tokens = tokens[1:]
        if not tokens or tokens[0] == "for":
            continue
        tokens = ci_unwrap(tokens)
        nested = nested_script(tokens)
        if nested:
            if not shell_only_notes(nested, inline):
                return False
            continue
        at = resolve_command(tokens)
        if at is None:
            continue
        word, rest = basename(tokens[at]), tokens[at + 1:]
        if word == "sed" and any(re.match(r"-[a-zA-Z]*i|--in-place", t) for t in rest):
            return False
        if word in NOTICE_WORDS or word in SHARED_SETUP or word in functions:
            continue
        if word == "git" and git_reads_only(rest):
            continue
        operand = _script_operand(tokens, at) if (
            word in FG_INTERPRETERS | INLINE_SCRIPT_SHELLS or SCRIPT_INTERPRETER.match(word)) else None
        if operand and basename(operand) in SHARED_SETUP:
            continue
        flags = INLINE_FLAGS if word in INLINE_SCRIPT_SHELLS else INLINE_FLAGS_BUT_SHELLS
        if inline and ((operand and not flags.intersection(rest)) or word in ("source", ".")
                       or ("/" in tokens[at] and not SYSTEM_PROGRAM.match(tokens[at]))):
            continue
        return False
    return True


def python_call_notes(node, own):
    """True when the call `node` of a Python hook only reads or prints. `own` holds the script's function names: their
    bodies are judged call by call, so a bare call of one adds nothing."""
    func = node.func
    if isinstance(func, ast.Name) and func.id in own:
        return True
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
    dotted = ast.unparse(func)
    if dotted in ("sys.stdout.write", "sys.stderr.write"):
        return True
    if name == "open":
        if dotted == "os.open":
            return False
        # `open(path, mode)` takes the mode second, and `Path.open(mode)` first: each place that may hold it is read.
        first = 1 if dotted in PATH_THEN_MODE else 0
        modes = node.args[first:2] + [k.value for k in node.keywords if k.arg == "mode"]
        return all(isinstance(m, ast.Constant) and not set("wax+") & set(str(m.value)) for m in modes)
    if dotted in ("subprocess.run", "subprocess.check_output"):
        words = node.args[0] if node.args else None
        if any(k.arg == "shell" for k in node.keywords) or not isinstance(words, ast.List):
            return False
        words = [w.value if isinstance(w, ast.Constant) else "" for w in words.elts]
        return words[:1] == ["git"] and git_reads_only(words[1:])
    return name in NOTICE_CALLS


def only_notes(root, rel):
    """True when the tracked script `rel` only reads or prints, False when it does more, None when that cannot be told."""
    text = read(root, rel)
    if text is None:
        return None
    if python_script(rel, text):
        tree = python_tree(rel, text)
        own = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        return all(python_call_notes(node, own) for node in ast.walk(tree) if isinstance(node, ast.Call))
    first = text.split("\n", 1)[0]
    if rel.endswith((".sh", ".bash", ".zsh")) or first.startswith("#!") and re.search(r"\b(ba|z|da)?sh\b", first):
        return shell_only_notes(text, False)
    return None


def probe_start_hooks(root):
    files = set(tracked(root))
    hooked = []
    for rel in LIFT_SETTINGS:
        if rel not in files:
            continue
        text = read(root, rel)
        if text is None:
            raise CannotRun("%s cannot be read as UTF-8" % rel)
        hooks = hooks_of(os.path.join(root, rel), text, "child")
        hooked += [command for _, command in hook_commands({"SessionStart": hooks.get("SessionStart", [])})]
    records = {rel: read(root, rel) for rel in sorted(files) if DECISION_RECORD.search(rel)} if hooked else {}
    gaps, unread = {}, {}
    for command in hooked:
        scripts, missing, wrapped = hook_scripts(command, files)
        inline = shell_only_notes(command, True)
        if inline is False:
            shown = one_line(command)[:80]
            gaps[shown] = ("  SessionStart: gap - the command `%s` sets up beside session-setup (move the step to "
                           ".session-setup.json, or to a script that a decision record names)" % shown)
        elif inline is None:
            unread[one_line(command)[:80]] = "it does not parse as shell"
        for word in missing:
            if basename(word) not in SHARED_SETUP:
                unread[word] = "no tracked file that can be read"
        for rel in dict.fromkeys(scripts):
            name = basename(rel)
            if name in SHARED_SETUP or name == HOOK_WRAPPER and wrapped:
                continue
            notes = only_notes(root, rel)
            named = re.compile(r"(?<![\w.-])%s(?![\w-]|\.\w)" % re.escape(name))
            if notes is True or any(text and named.search(text) for text in records.values()):
                continue
            if notes is None:
                unread[rel] = "not a shell or Python script, so whether it only prints cannot be told"
            else:
                gaps[rel] = ("  %s: gap - a SessionStart hook runs it, it sets up beside session-setup, and no decision "
                             "record names it (move the step to .session-setup.json, or name the step and why in a "
                             "record)" % rel)
    lines = list(gaps.values()) + ["  %s: unknown - %s" % pair for pair in unread.items()]
    if gaps:
        return finish("start-hooks", lines, "out - %d start hook(s) set up with no record" % len(gaps), 1)
    if unread:
        return finish("start-hooks", lines, "unknown - %d start hook(s) cannot be judged" % len(unread), 2)
    return finish("start-hooks", lines, "in shape", 0)


GROUPS["start-hooks"] = probe_start_hooks

# {group: why claude-settings' own tree does not take it}: the `parent` mode runs every other group of GROUPS.
PARENT_SKIPS = {
    "words": "our GLOSSARY.md is the one that defines these names, and the checks.yml step `Glossary homes and avoided names` reads it.",
    "supersede": "it compares a child's rules with ours, and these are ours.",
    "restates": "it looks for a child's copy of our records, and these are our records.",
    "lag": "it measures how far a child is behind us.",
    "hooks": "it reads the live settings.json of the machine it runs on, not the tree.",
    "aligned": "it reads a pull request, which the checks.yml step `Rules and records move together` does.",
    "scorecard": "it is no judge: it reads stdin and writes the child's scorecard file.",
    "test-pick": "the job `scope` of checks.yml picks our suites in its step `Detect which jobs and suites this change needs`, "
                 "which the step `Scope detector fixture suite` holds.",
    "lists": "our old copies are a known gap (debt `parent-copied-lists`), and the checks.yml step `Copied lists check` "
             "fails a pull request that adds a copy or changes the strings of a copied list.",
    "map": "the checks.yml step `Map check` runs the same check on this tree, and installs the typescript that it needs.",
}

_NO_SHOTS = "our own pages have no screenshot config and no token file (debt `own-pages-have-no-shots`), and no suite holds this."
# {group: {item: why}}: the items alone that our tree does not take, of a group whose other items run.
PARENT_ITEM_SKIPS = {
    "design": {item: _NO_SHOTS for item in ("screens named", "sizes named", "themes named", "screenshot command", "token file")},
    "ci": {
        "draft-skip": "the probe cannot read our job conditions on a draft, which runs the lint jobs by design; the checks.yml "
                      "step `all-jobs-passed job list fixture suite` holds which jobs start, and no suite holds the draft state "
                      "in the concurrency group.",
        "queue-ready": "the probe cannot read our step conditions and diff bases on a merge group, which the checks.yml steps "
                       "`Checks step scope suite` and `all-jobs-passed job list fixture suite` hold.",
        "scope-flag": "the probe does not follow the script that our scope step calls, .github/scripts/ci-scope.sh. It turns "
                      "every flag on for a schedule and a hand start, which the checks.yml step `Scope detector fixture suite` "
                      "holds.",
    },
}
PARENT_ITEM = re.compile(r"  ([^:]+): (gap|partial|unknown|known gap|pass|n/a) - ")


def parent_group(group, probe, root):
    """The exit code of `probe` on our tree, with the items PARENT_ITEM_SKIPS names left out of it and of its verdict."""
    skips = PARENT_ITEM_SKIPS.get(group)
    if not skips:
        return probe(root)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = probe(root)
    lines = out.getvalue().splitlines()
    items = [PARENT_ITEM.match(line) for line in lines[1:]]
    if not any(items):  # n/a, or a verdict with no items to leave out
        print(out.getvalue(), end="")
        return code
    kept, grades = [], set()
    for line, item in zip(lines[1:], items):
        if item and item.group(1) in skips:
            continue
        kept.append(line)
        if item:
            grades.add(item.group(2))
    verdict, code = (("out", 1) if "gap" in grades else ("unknown", 2) if "unknown" in grades else
                     ("partial", 1) if "partial" in grades else ("in shape", 0))
    off = ["  %s: n/a on parent - %s" % pair for pair in skips.items()]
    return finish(group, off + kept, verdict, code)


def main_parent(argv):
    """The parent mode: `parent <root>`. Exit 0: every group passes or is skipped. 1: a gap. 2: no gap, a group unread."""
    if len(argv) != 1 or argv[0].startswith("-") or not os.path.isdir(argv[0]):
        print("usage: compliance_probes.py parent <claude-settings root>", file=sys.stderr)
        return 2
    root, codes = os.path.abspath(argv[0]), set()
    for group, probe in list(GROUPS.items()):
        if group in PARENT_SKIPS:
            print("%s: n/a on parent - %s" % (group, PARENT_SKIPS[group]))
            continue
        if group in WARNING_GROUPS:
            report_only(group, root)
            sys.stdout.flush()
            continue
        try:
            codes.add(parent_group(group, probe, root))
        except CannotRun as err:
            print("%s: unknown - %s" % (group, err))
            codes.add(2)
        except (Exception, SystemExit) as err:  # one crash must not stop the groups after it
            print("%s: unknown - the probe crashed: %s" % (group, one_line(repr(err))))
            codes.add(2)
        sys.stdout.flush()
    code = 1 if 1 in codes else 2 if codes - {0} else 0
    if code:
        print("parent: this is our own tree judged as a child is. A group or item that does not fit it gets its reason in "
              "PARENT_SKIPS or PARENT_ITEM_SKIPS.")
    return code


def run_warned(group, root):
    """(exit code, printed lines) of `group` on `root`, printed. A crash or CannotRun is unknown, exit code 2."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = GROUPS[group](root)
    except CannotRun as err:
        out.write("%s: unknown - %s\n" % (group, err))
        code = 2
    except Exception as err:  # a crash exits 1, which would fail the caller's run
        out.write("%s: unknown - the probe crashed: %r\n" % (group, err))
        code = 2
    text = out.getvalue()
    sys.stdout.write(text)
    return code, text


def command(level, title, text):
    """Print one GitHub workflow command. It is one line: GitHub reads these three escapes back."""
    data = text.rstrip("\n").replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print("::%s title=%s::%s" % (level, title, data))


def report_only(group, root):
    """Run `group` and never fail the caller: a gap or an unknown is one GitHub warning that says which, and exit 0."""
    code, text = run_warned(group, root)
    if code:
        command(WARNING_GRADE, "%s (report only)" % group, text)
    return 0


def refuse_slugs(root, code, text):
    """The refusal text for a long name the change brings in, or "". An old long name that the change touches warns.
    A git or layout read that fails gives "": the group's own lines already say unknown."""
    try:
        import check_record_slugs
        new, touched = check_record_slugs.long_names(root)
    except Exception:
        return ""
    if touched:
        command(WARNING_GRADE, "slugs", "shorten each old long name this change touches and re-point its cites: "
                + ", ".join(touched))
    if not new:
        return ""
    return "%s: a record name is %d characters or fewer; rename it and re-point its cites" % (", ".join(new), check_record_slugs.MAX)


def refuse_hookpaths(root, code, text):
    """The refusal text for a gap (exit 1) of hookpaths, or "". An unknown (exit 2) is no gap."""
    return text if code == 1 else ""


MERGE_CHECKS = {"slugs": refuse_slugs, "hookpaths": refuse_hookpaths}


def merge_check(group, root):
    """The child CI run of `group`: exit 1 only for what MERGE_CHECKS refuses. Every other gap or unknown is one warning."""
    code, text = run_warned(group, root)
    refused = MERGE_CHECKS[group](root, code, text)
    if refused:
        command("error", group, refused)
        return 1
    if code:
        command(WARNING_GRADE, "%s (report only)" % group, text)
    return 0


def main_lines(argv):
    """The lines mode: `lines <root> [--base <ref>]`. An unreadable base exits 2 and names it."""
    usage = ("usage: compliance_probes.py lines <child root> [--base <ref>]\n"
             "An empty answer with exit 0: the commits owe no line, and no rule file or decision record is uncommitted.")
    base = LINES_BASE
    if len(argv) == 3 and argv[1] == "--base" and argv[2] and not argv[2].startswith("-"):
        base = argv[2]
    elif len(argv) != 1:
        print(usage, file=sys.stderr)
        return 2
    if argv[0].startswith("-") or not os.path.isdir(argv[0]):
        print(usage, file=sys.stderr)
        return 2
    try:
        return probe_lines(os.path.abspath(argv[0]), base)
    except CannotRun as err:
        print("lines: unknown - base %s: %s" % (base, err), file=sys.stderr)
        return 2


PASSING = ("in shape", "pass", "n/a", "parent-covered")


def grade_class(group, grade):
    """None, "miss" or "unknown" for a printed score or item grade of `group`."""
    if grade == "unknown":
        return "unknown"
    # A child with no workflow has no check at all, so its `n/a` is no pass.
    return None if grade in PASSING and not (group == "ci" and grade == "n/a") else "miss"


def one_line(text):
    return " ".join(str(text).split())


UNCOUNTED = ("excepted", "left", "note", "warn")  # classes that strict prints and counts neither as a miss nor as an unknown


def judge(group, text, exceptions=None, left_out=None):
    """The (class, line) rows of what `group` printed. `exceptions` (Exceptions) may turn an item's miss into an
    `excepted` row. `left_out` {item name: line that says why} turns that item into a `left` row."""
    verdict, rows, ungraded = None, [], []
    for line in text.splitlines():
        head, item = GROUP_LINE.match(line), ITEM_LINE.match(line)
        if head and head.group(1) == group:
            verdict = (grade_class(group, head.group(2)), one_line(line))
        elif group == "lag" and line.strip().startswith(LAG_PIN_LINE):  # a pin with a reason: a miss with no grant
            kind = "miss" if line.rstrip().endswith(LAG_NO_GRANT) else "note"
            rows.append((kind, "%s: %s" % (group, one_line(line))))
        elif group == "lag" and line.strip().startswith(LAG_UNREAD_LINE):  # beside the items: one read did not run
            rows.append(("unknown", "%s: unknown - %s" % (group, one_line(line).removeprefix(LAG_UNREAD_LINE))))
            if exceptions:
                exceptions.unread_groups.add(group)
        elif group == "test-pick" and line.strip().startswith("every-code-file: "):  # what was asked, on a pass too
            rows.append(("note", one_line(line)))
        elif line.strip().startswith(EXEMPTION_PASSES + ": "):
            rows.append(("exemption", "%s: %s" % (group, one_line(line))))
        elif item:
            kind, key = grade_class(group, item.group(2)), "%s: %s" % (group, item.group(1).strip())
            row = (kind, "%s: %s" % (group, one_line(line)))
            if left_out and item.group(1).strip() in left_out:
                if exceptions:
                    exceptions.unread.add(key)  # not judged here, so its row is not stale
                rows.append(("left", left_out[item.group(1).strip()]))
                continue
            if exceptions:
                row = exceptions.apply(key, item.group(2), item.group(3).rstrip(), row)
            if kind:
                rows.append(row)
        elif group == "words" and line.startswith("unread: "):  # a file no read judged
            rows.append(("unknown", "%s: %s" % (group, one_line(line))))
        elif group == "words" and RETIRED_DETAIL in line:  # each retired name is a miss of its own
            rows.append(("miss", "%s: %s" % (group, one_line(line))))
        elif line[:1].isspace() and line.strip():
            ungraded.append("\n  " + one_line(line))
    if exceptions and (verdict is None or verdict[0] == "unknown"):
        exceptions.unread_groups.add(group)
    if verdict is None:
        return rows + [("unknown", "%s: unknown - the probe printed no verdict" % group)]
    kinds = [kind for kind, _ in rows]
    # Excused and left-out items carry the group's miss when no other item missed. A `test-pick` that skips for no change is
    # `partial` by that alone, which no item line says.
    carried = ("excepted" in kinds or "left" in kinds) and "miss" not in kinds and not (group == "test-pick" and "skip-any: 0 of " in verdict[1])
    # The group line stands for a score that no item line carries, as an `out` with ungraded findings.
    if verdict[0] and verdict[0] not in kinds and not (verdict[0] == "miss" and carried):
        kind, line = verdict
        # The findings ride in the group's own row, so they show and the group counts once.
        rows.insert(0, (kind, line + "".join(ungraded) if kind == "miss" else line))
    elif verdict[0] == "miss" and ungraded and "miss" in kinds:
        # The group line and its findings ride on the first graded miss, so they show and add nothing to the count.
        at = [kind for kind, _ in rows].index("miss")
        rows[at] = ("miss", verdict[1] + "".join(ungraded) + "\n" + rows[at][1])
    return [("miss" if kind == "exemption" else kind, line) for kind, line in rows]


def captured(run):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        run()
    return out.getvalue()


def lag_left_out(root, rows):
    """{lag item name: line that says why} of the items strict does not count: the `rows` so far hold layout's miss for a
    child not rolled out, and a child whose CI is off (ci_off) has no test on merge by design."""
    left = {}
    if any(line.startswith("layout: not rolled out") for _, line in rows):
        for name in ("rolled-out mark", "layout-extras.json"):
            left[name] = "lag: %s counted once, under layout: not rolled out" % name
    try:
        if ci_off(root, tracked(root)):
            left["no test on merge"] = ('lag: no test on merge left out: a private repo with requiredChecks "none" '
                                        "and no pull_request workflow waits for compliance")
    except CannotRun:
        pass  # the item then counts, and `ci` names the file it cannot read
    return left


def strict_group(group, root, exceptions=None, left_out=None):
    at = os.path.dirname(HERE) if group == "hooks" else root
    try:
        return judge(group, captured(lambda: GROUPS[group](at)), exceptions, left_out)
    except CannotRun as err:
        why = one_line(err)
    except (Exception, SystemExit) as err:
        why = "the probe crashed: %s" % one_line(repr(err))
    if exceptions:
        exceptions.unread_groups.add(group)
    return [("unknown", "%s: unknown - %s" % (group, why))]


def strict_copies(root):
    try:
        import find_copies  # the one home of the copy read
        found = json.loads(captured(lambda: find_copies.main([root, "--json"])))
        return ([("miss", "copies: miss - skill %s copied at %s (%s)" % (s["skill"], s["child_path"], s["state"]))
                 for s in found["skills"]]
                + [("miss", "copies: miss - %s copies %s (%s)" % (f["child"], f["parent"], f["kind"]))
                   for f in found["files"]])
    except (Exception, SystemExit) as err:  # output that is not JSON is its own `unknown:` line
        return [("unknown", "copies: unknown - find_copies gave no answer: %s" % one_line(repr(err)))]


AGENT_FILE = re.compile(r"\.claude/agents/[^/]+\.md")


def strict_agents(root):
    """The rows of check_agent_models over the child's tracked agent files; none when it tracks no agent file."""
    rows = []
    try:
        import check_agent_models  # the one home of what an agent file must hold
        for rel in (rel for rel in tracked(root) if AGENT_FILE.fullmatch(rel)):
            path = os.path.join(root, *rel.split("/"))
            out, code = io.StringIO(), None
            try:
                with contextlib.redirect_stdout(out):
                    code = check_agent_models.main([path])
            except (OSError, UnicodeError) as err:
                rows.append(("unknown", "agents: unknown - %s cannot be read: %s" % (rel, type(err).__name__)))
                continue
            if code:
                said = out.getvalue().replace(path, rel).splitlines() or ["%s: exit %d" % (rel, code)]
                rows += [("miss" if code == 1 else "unknown", "agents: %s - %s" % ("miss" if code == 1 else "unknown",
                                                                                    one_line(line))) for line in said]
    except (Exception, SystemExit) as err:
        rows.append(("unknown", "agents: unknown - the agent check crashed: %s" % one_line(repr(err))))
    return rows


def strict_child(root):
    """The rows of what only strict reads: the child's tree state and the exemption file it writes for itself."""
    rows = []
    changed = ruled_store.uncommitted_paths(root, ["."])
    if changed is None:
        rows.append(("unknown", "tree: unknown - git status gave no answer"))
    elif changed:
        rows.append(("unknown", "tree: unknown - uncommitted: %s" % cut_list.joined(changed, 3)))
    try:
        if ci_exemption(root, tracked(root))[0]:
            rows.append(("miss", "ios: miss - %s is the child's own exemption" % IOS_CI_EXEMPTION))
    except CannotRun as err:
        rows.append(("unknown", "ios: unknown - %s" % one_line(err)))
    return rows


# The files that mark their rows, the heading over the rows, and one row's text: a table line, or a numbered item
# up to the next item or heading.
HAND_FILES = (("skills/compliance-check/probes.md", "Probes per group", r"(?m)^\|.*"),
              ("skills/ci-hygiene/SKILL.md", "Audit a repo", r"(?ms)^\d+\. .*?(?=^\d+\. |^#{1,6} |\Z)"))
HAND_MARK = re.compile(r"<!-- hand:([\w.-]+)( n/a)?( warn)?(?: w(\d+))?(?: reads:((?: [^\s>]+)+))? -->")
HAND_ANY = re.compile(r"<!-- hand:.*?(?:-->|$)")  # a marker, one that HAND_MARK cannot parse included
# One pair of the gap cell of the `hand` group line; a pair after the first names the rows that were read at it.
HAND_HEAD = re.compile(r"child ([0-9a-f]{40}), parent ([0-9a-f]{40})(?:: ([\w.-]+(?:, [\w.-]+)*))?")
HAND_MISS = ("gap", "known gap", "partial", "out", "not rolled out")
QUOTE_MIN = 12  # characters of a quote from a cited line
# may_na: the marker allows n/a. words: the row without its markers. raised: the marker's w number. reads: the git
# pathspecs of the files the row reads, empty when any file can break its answer. warn: a fault of its reading is a
# warning, and counts neither as a miss nor as an unknown.
HandRow = collections.namedtuple("HandRow", "may_na words raised reads warn")


def hand_rows(text, heading, row):
    """{id: HandRow} of the hand markers under `## heading`."""
    lines, fence = [], None
    for line in text.split("\n"):
        lines.append(" " + line if fence else line)  # indented, a fenced line starts no heading and no item
        fence = fence_after(fence, line)
    text = "\n".join(lines)
    parts = re.split(r"(?m)^## %s[ \t\r]*$" % re.escape(heading), text, maxsplit=1)
    body = re.split(r"(?m)^## ", parts[1], maxsplit=1)[0] if len(parts) == 2 else ""
    rows = {}
    for block in re.findall(row, body):
        block = " ".join(block.split())
        words = " ".join(HAND_ANY.sub("", block).split())
        for mark in HAND_ANY.findall(block):
            found = HAND_MARK.fullmatch(mark)
            if found:
                name, na, warn, raised, reads = found.groups()
                rows[name] = HandRow(bool(na), words, int(raised or 0), tuple((reads or "").split()), bool(warn))
            else:  # kept under its raw text, so it has no reading and is never dropped
                rows[mark] = HandRow(False, words, 0, (), False)
    return rows


def hand_table(text):
    """([(score, gap cell) of each `hand` group row], {id: [(grade, finding, source)]}) of the scorecard's table."""
    heads, readings = [], {}
    for line in text.split("\n"):
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) != 5:
            continue
        if cells[0] == "hand":
            heads.append((cells[1], cells[3]))
        elif cells[0].startswith("hand: "):
            readings.setdefault(cells[0][len("hand: "):], []).append((cells[1], cells[3], cells[4]))
    return heads, readings


def run_fault(repo, ids):
    """Why the runs `ids` do not prove a reading, or None."""
    if len(set(ids)) < 2 or not all(re.fullmatch("[0-9]+", i) for i in ids):
        return "a runs source names two or more run ids"
    token = os.environ.get("GITHUB_TOKEN", "").strip() or os.environ.get("GH_TOKEN", "").strip()
    if not token:
        return "no GITHUB_TOKEN or GH_TOKEN to read the runs with"
    if not repo:
        return "the child has no GitHub origin to read the runs of"
    for number in ids:
        try:
            status, body = facts_api(repo, token, "actions/runs/" + number)
        except CannotRun as err:
            return str(err)
        if status != 200 or not isinstance(body, dict):
            return "run %s is not a run of %s" % (number, repo)
        if body.get("status") != "completed":
            return "run %s is not finished" % number
    return None


def longest_job_check(repo, ids, quote):
    """(why `quote` does not name a last-ending job of each run `ids`, or None, the lines that give that job's seconds
    and its lead over the next job). Runs may end on different jobs, so the quote may name any number. The rollup ends after every job it needs, so it is no candidate. run_fault
    has read each run first, so the token and the repo exist."""
    token = os.environ.get("GITHUB_TOKEN", "").strip() or os.environ.get("GH_TOKEN", "").strip()
    runs = []  # (run id, {job name: (start, end)}) of the jobs that ran
    for number in ids:
        try:
            status, body = facts_api(repo, token, "actions/runs/%s/jobs?per_page=100" % number)
            jobs = body["jobs"] if status == 200 else None
            if jobs is None or body["total_count"] > len(jobs):
                return "the jobs list of run %s cannot be read whole" % number, []
            times = {job["name"]: tuple(datetime.datetime.strptime(job[key], "%Y-%m-%dT%H:%M:%SZ")
                                        for key in ("started_at", "completed_at"))
                     for job in jobs if job["conclusion"] != "skipped" and job["name"] != REQUIRED_CHECK}
        except CannotRun as err:
            return str(err), []
        except (KeyError, TypeError, ValueError):
            return "the jobs list of run %s cannot be read" % number, []
        if not times:
            return "run %s has no job to time" % number, []
        runs.append((number, times))
    # Longest name first, so `suite (1)` is not also read as a job named `suite`.
    names = sorted({name for _, times in runs for name in times}, key=len, reverse=True)
    named = set(re.findall(r"(?<![\w-])(?:%s)(?![\w-])" % "|".join(map(re.escape, names)), quote))
    lines = []
    for number, times in runs:
        end = max(done for _, done in times.values())
        last = sorted(name for name, (_, done) in times.items() if done == end)
        job = next((name for name in last if name in named), None)
        if job is None:
            return "run %s ends on %s, which the quote does not name" % (number, ", ".join(last)), []
        others = [done for name, (_, done) in times.items() if name != job]
        lead = ("ended %d s after the next job" % (end - max(others)).total_seconds()) if others else "was the only job"
        lines.append("run %s: %s ran %d s and %s" % (number, job, (end - times[job][0]).total_seconds(), lead))
    return None, lines


def proof_fault(root, repo, card, files, finding, source):
    """(why a `pass` reading is not proven or None, the {(path, line)} it cites). A `ran` command is never run."""
    if source == "none cited":
        return "no source is cited", set()
    if len(finding) < 2 or finding[0] != '"' or finding[-1] != '"':
        return "a pass quotes its proof, in double quotes, before the source", set()
    quote = finding[1:-1]
    if not quote.strip():
        return "the quote is empty", set()
    kind, _, rest = source.partition(" ")
    if kind == "ran":
        return (None if rest.strip() else "the ran source names no command"), set()
    if kind == "runs":
        return run_fault(repo, [i.strip() for i in rest.split(",")]), set()
    if kind == "commit":
        for sha in (s.strip() for s in rest.split(",")):
            done = re.fullmatch("[0-9a-f]{7,40}", sha) and git_ok(root, "rev-parse", "--verify", "--quiet", sha + "^{commit}")
            if not done or done.returncode != 0:
                return "commit %s does not resolve in the child" % sha, set()
        return None, set()
    cites = [re.fullmatch(r"(.+):([0-9]+)", part.strip()) for part in source.split(",")]
    if not all(cites):
        return "the source is no form strict reads: path:line, ran, commit or runs", set()
    if len(quote) < QUOTE_MIN:
        return "the quote is under %d characters" % QUOTE_MIN, set()
    cited = set()
    for at, cite in enumerate(cites):
        rel, number = cite.group(1), int(cite.group(2))
        if rel == card:
            return "the scorecard cannot prove its own reading", cited
        if rel not in files:
            return "%s is not a tracked file of the child" % rel, cited
        try:
            with open(os.path.join(root, *rel.split("/")), "rb") as handle:
                held = handle.read().decode("utf-8", "replace").split("\n")  # git grep counts lines the same way
        except OSError:
            return "%s cannot be read" % rel, cited
        if held[-1] == "":
            held.pop()
        if not 0 < number <= len(held):
            return "%s has no line %d" % (rel, number), cited
        if at == 0 and quote not in held[number - 1]:
            return "the quote is not on %s:%d" % (rel, number), cited
        cited.add((rel, number))
    return None, cited


def sleep_hits(root, card):
    """The (path, line) of each line that holds `sleep` in a WAITER_FILES file of the child, tests and the scorecard aside."""
    done = git_ok(root, "grep", "-n", "-z", "-I", "--no-color", "-e", "sleep")
    if done is None or done.returncode not in (0, 1):
        raise CannotRun("git grep gave no answer")
    hits = []
    for line in done.stdout.decode("utf-8", "replace").split("\n"):
        parts = line.split("\0", 2)
        if len(parts) == 3 and parts[0] != card and WAITER_FILES.search(parts[0]) and not TEST_PATH.search(parts[0]):
            hits.append((parts[0], int(parts[1])))
    return hits


def hand_heads(cell):
    """[(child commit, parent commit, [row id])] of the group line's gap cell, the first pair with no ids, or None."""
    found = [HAND_HEAD.fullmatch(part) for part in cell.split("; ")]
    if not all(found) or found[0].group(3) or not all(pair.group(3) for pair in found[1:]):
        return None
    return [(pair.group(1), pair.group(2), pair.group(3).split(", ") if pair.group(3) else []) for pair in found]


def diff_paths(root, *args):
    """The set of paths that `git diff --name-only` with `args` names, or None when git cannot compare."""
    done = git_ok(root, "diff", "--name-only", "--no-renames", "-z", *args)
    if done is None or done.returncode != 0:
        return None
    return {p for p in done.stdout.decode("utf-8", "replace").split("\0") if p}


def row_changes(root, child, reads, cited, changed):
    """The paths of `changed` that the row's `reads` pathspecs hold or its reading cites, sorted, or None when git
    cannot compare. A cited path matches by exact name, so that no exclusion in `reads` hides it."""
    held = diff_paths(root, child, "HEAD", "--", *reads)
    return None if held is None else sorted((held | cited) & changed)


def hand_rows_at(parent, ref):
    """{id: HandRow} of both HAND_FILES at the commit `ref`, or in the working tree when `ref` is None. A file that the
    commit does not give returns that file's path, a str."""
    rows = {}
    for rel, heading, row in HAND_FILES:
        if ref is None:
            text = read(parent, rel) or ""
        else:
            done = git_ok(parent, "show", "%s:%s" % (ref, rel))
            if done is None or done.returncode != 0:
                return rel
            text = done.stdout.decode("utf-8", "replace")
        rows.update(hand_rows(text, heading, row))
    return rows


def words_only(parent, sha, rid, then):
    """True when each change of the row `rid`'s words since the commit `sha` (its rows: `then`) raised its w number,
    step by step along the first-parent line and then the working tree. None when git cannot list the steps."""
    span = "%s..HEAD" % sha
    line = git_ok(parent, "rev-list", "--first-parent", "--parents", span)
    head = git_ok(parent, "rev-parse", "HEAD")
    paths = [rel for rel, _, _ in HAND_FILES]
    steps = git_ok(parent, "rev-list", "--first-parent", "--reverse", span, "--", *paths)
    if any(done is None or done.returncode != 0 for done in (line, head, steps)):
        return None
    walked = line.stdout.decode("ascii", "replace").splitlines()
    on_line = walked[-1].split()[1:2] == [sha] if walked else head.stdout.decode("ascii", "replace").strip() == sha
    if not on_line:
        return False
    last = then.get(rid)
    for ref in steps.stdout.decode("ascii", "replace").split() + [None]:
        rows = hand_rows_at(parent, ref)
        if isinstance(rows, str):
            return None
        now = rows.get(rid)
        if not now or not last or (now.words != last.words and now.raised <= last.raised):
            return False
        last = now
    return True


def named_files(paths):
    """Up to three `paths` whole, else the first three and their total."""
    return ", ".join(paths) if len(paths) <= 3 else cut_list.joined(paths, 3)


def strict_hand(root, repo, exceptions=None, only=None, passed=None):
    """(miss, unknown and warning rows, the lines that show what strict did not check, hand rows) of the child's
    readings. A `warn` row with a fault gives one warning row, and is not counted as read when unread. With
    `only`, a marker id, that row's reading is judged and no other. `passed` gets {id: finding} of each proven `pass`."""
    parent = os.path.dirname(HERE)
    marks = {}
    for rel, heading, row in HAND_FILES:
        found = hand_rows(read(parent, rel) or "", heading, row)
        if not found:  # a moved heading or an unreadable file must not drop its rows in silence
            return [("unknown", "hand: unknown - no hand marker read in the parent's %s" % rel)], [], 0
        marks.update(found)
    try:
        card = layout.path(root, "scorecard")
    except layout.LayoutError as err:
        raise CannotRun(str(err))
    files = set(tracked(root))
    text = read(root, card) if card in files else None
    if text is None:
        return [("unknown", "hand: unknown - no tracked, readable scorecard at %s" % card)], [], 0
    heads, readings = hand_table(text)
    pairs = hand_heads(heads[0][1]) if len(heads) == 1 else None
    if not pairs:
        return [("unknown", 'hand: unknown - %s needs one group line "hand: in shape - child <40-hex>, parent <40-hex>", '
                 'then for rows read later "; child <40-hex>, parent <40-hex>: <id>, <id>"' % card)], [], 0
    at, twice, named = {}, set(), set()  # at: {id: (child commit, parent commit)} of the rows read later
    for child_sha, parent_sha, ids in pairs[1:]:
        for rid in ids:
            twice |= {rid} if rid in named else set()
            named.add(rid)
            at[rid] = (child_sha, parent_sha)
    rows, notes = [], []
    if heads[0][0] != "in shape":
        rows.append(("unknown", "hand: unknown - the group line scores `%s`, not `in shape`" % heads[0][0]))
    held = {}  # {id of a `warn` row: its faults}

    def place(rid):
        return held.setdefault(rid, []) if rid in marks and marks[rid].warn else rows

    for rid in sorted(twice):
        if not only or rid == only:
            place(rid).append(("unknown", "hand: %s: unknown - the group line names it twice" % rid))
    for rid in () if only else sorted((set(readings) | named) - set(marks)):
        rows.append(("unknown", "hand: %s: unknown - no marker has this id" % rid))
    changes = {}  # {child commit: the files but the scorecard that changed since it, or None}
    parents = {}  # {parent commit: its rows, or None}
    unlisted, kept = {}, {}  # {child commit: [id]} of the rows with no list, and of the listed rows that stay fresh
    for rid, mark in marks.items():
        if only and rid != only:
            continue
        got = readings.get(rid, [])
        child_sha, parent_sha = at.get(rid, pairs[0][:2])
        if child_sha not in changes:
            found = diff_paths(root, child_sha, "HEAD")
            changes[child_sha] = None if found is None else found - {card}
            if found is None:
                rows.append(("unknown", "hand: unknown - stale: git cannot compare child %s with HEAD" % child_sha))
        if parent_sha not in parents:
            found = hand_rows_at(parent, parent_sha)
            parents[parent_sha] = None if isinstance(found, str) else found
            if isinstance(found, str):
                rows.append(("unknown", "hand: unknown - stale: %s cannot be read at parent %s" % (found, parent_sha)))
        changed, then = changes[child_sha], parents[parent_sha]
        fault = None
        if len(got) != 1:
            fault = "%d readings, not one" % len(got) if got else "no reading"
        else:
            grade, finding, source = got[0]
            was = then.get(rid) if then is not None else None
            if then is not None and (not was or was.words != mark.words):
                raised = was is not None and mark.raised > was.raised
                fresh = words_only(parent, parent_sha, rid, then) if raised else False
                if fresh is None:
                    fault = ("stale: the row's text changed since parent %s, and git cannot list the changes since"
                             % parent_sha[:7])
                elif not fresh:
                    fault = ("stale: the row's text changed since parent %s, and no raised w number marks each change as "
                             "words only" % parent_sha[:7])
        if not fault:
            # A stale reading is still judged, so that a stale `gap` prints its miss.
            moved = []
            if changed and not mark.reads:
                unlisted.setdefault(child_sha, []).append(rid)
            elif changed:
                cited = {found.group(1) for found in
                         (re.fullmatch(r"(.+):([0-9]+)", part.strip()) for part in source.split(",")) if found}
                moved = row_changes(root, child_sha, mark.reads, cited, changed)
                if moved is None:
                    place(rid).append(("unknown", one_line('hand: %s: unknown - stale: git cannot compare child %s with HEAD for '
                                                     'its list "%s"' % (rid, child_sha[:7], " ".join(mark.reads)))))
                elif moved:
                    place(rid).append(("unknown", one_line("hand: %s: unknown - stale: files this row reads changed since child "
                                                     "%s: %s" % (rid, child_sha[:7], named_files(moved)))))
                if exceptions and (moved or moved is None):  # a stale reading proves no pass, so its row is not stale
                    exceptions.unread.add("hand: %s" % rid)
            if grade in HAND_MISS:
                row = ("miss", one_line("hand: %s: %s - %s (%s)" % (rid, grade, finding, source)))
                place(rid).append(exceptions.apply("hand: %s" % rid, grade, finding, row)
                                  if exceptions and not mark.warn else row)
            elif grade != "pass":
                fault = "`%s` is no grade of a reading: pass, gap, partial or out" % grade
            elif finding.startswith("n/a:"):
                # A reason that ends in parentheses was split off as a source; put it back.
                reason = finding if source == "none cited" else "%s (%s)" % (finding, source)
                if not mark.may_na:
                    fault = "n/a is not allowed for this row"
                elif not reason[len("n/a:"):].strip():
                    fault = "n/a gives no reason"
                else:
                    notes.append(one_line("hand: %s: %s" % (rid, reason)))
            else:
                fault, cited = proof_fault(root, repo, card, files, finding, source)
                if not fault and rid == "waiter-loops":
                    missing = ["%s:%d" % hit for hit in sleep_hits(root, card) if hit not in cited]
                    if missing:
                        fault = "sleep hits not among the cited lines: %s" % cut_list.joined(missing, 10)
                if not fault and rid == "ci-longest-job" and source.startswith("runs "):
                    ids = [i.strip() for i in source[len("runs "):].split(",")]
                    fault, timed = longest_job_check(repo, ids, finding[1:-1])
                    notes += [one_line("hand: %s: %s" % (rid, line)) for line in timed]
                if not fault and source.startswith("ran "):
                    notes.append(one_line("hand: %s: %s - %s, not run by strict" % (rid, source, finding)))
                if not fault and passed is not None:
                    passed[rid] = finding
            if not fault and changed and mark.reads and moved == []:
                kept.setdefault(child_sha, []).append(rid)
        if fault:
            place(rid).append(("unknown", one_line("hand: %s: unknown - %s" % (rid, fault))))
            if exceptions:
                exceptions.unread.add("hand: %s" % rid)
    for child_sha, ids in unlisted.items():
        for rid in [rid for rid in ids if marks[rid].warn]:
            place(rid).append(("unknown", one_line("hand: %s: unknown - stale: the row lists no files it reads, and files "
                                                   "changed since child %s" % (rid, child_sha[:7]))))
        ids = [rid for rid in ids if not marks[rid].warn]
        if not ids:
            continue
        rows.append(("unknown", one_line("hand: unknown - stale: %d row(s) list no files they read, and files changed since "
                                         "child %s: %s; read again: %s"
                                         % (len(ids), child_sha[:7], named_files(sorted(changes[child_sha])),
                                            ", ".join(ids)))))
    for child_sha, ids in kept.items():
        notes.append("hand: %d row(s) kept, no file they read changed since child %s: %s"
                     % (len(ids), child_sha[:7], ", ".join(ids)))
    unread = 0
    for rid, faults in held.items():
        if not faults:
            continue
        # One line: the miss when there is one, since it says what the gap is.
        line = next((line for kind, line in faults if kind == "miss"), faults[0][1])
        rows.append(("warn", "warning: " + line))
        unread += any(kind == "unknown" for kind, _ in faults)
        if exceptions:  # its item is not judged, so no exception row of it is stale
            exceptions.unread.add("hand: %s" % rid)
    return rows, notes, len(marks) - unread


# The named exceptions of a strict run, beside this file (decision `strict-run`). Only the parent's copy is read.
EXCEPTIONS_FILE = "compliance_exceptions.json"
SHARED_ROW = "test-pick: shared"  # the one row that names files


class Exceptions:
    """The list's rows for one child, and what the run read of each row's item.

    A row excuses a miss of its own item and grade in its own repo. A row with a fault excuses nothing and is a miss
    in each run. A stale row of this child is a miss: its item passes.

    The shared row is judged by its own files (`picked`) instead, since a `shared` line is cut at three files and names
    no data file that no recent change holds. It is in use when one of them is wide. A narrow or gone file is a miss, and so is a file that no rule
    names a test for. It is stale when none of its files is wide, has no rule or had a failed select."""

    def __init__(self, repo):
        self.repo, self.rows, self.faults = repo, [], []
        self.missed, self.unread, self.unread_groups = set(), set(), set()
        self.picked = {}  # a file of the shared row -> pick_check's answer, or None
        self.printed = [], True  # (the files the `shared` line prints, whether that is all of them)
        try:
            with open(os.path.join(HERE, EXCEPTIONS_FILE), "rb") as handle:
                listed = json.loads(handle.read().decode("utf-8"))
        except FileNotFoundError:
            return  # no list reads as an empty one
        except (OSError, ValueError) as err:
            self.faults.append(" is not readable JSON: %s" % one_line(err))
            return
        if not isinstance(listed, list):
            self.faults.append(" is not a JSON list")
            return
        for number, row in enumerate(listed, 1):
            fault = self.fault(row)
            if fault:
                self.faults.append(" row %d: %s" % (number, fault))
            elif repo and row["repo"].casefold() == repo.casefold():
                self.rows.append(row)
                if row["row"] == SHARED_ROW:
                    self.picked.update(dict.fromkeys(row["paths"]))

    @staticmethod
    def fault(row):
        """Why `row` is no exception row, or None."""
        if not isinstance(row, dict):
            return "not an object"
        for name in ("row", "grade", "repo", "reason", "grant"):
            if not isinstance(row.get(name), str) or not row[name].strip():
                return "`%s` is missing or empty" % name
        parent = os.path.dirname(HERE)
        group, _, item = row["row"].partition(": ")
        if group == "hand":
            known = any(item in hand_rows(read(parent, rel) or "", heading, mark) for rel, heading, mark in HAND_FILES)
        else:
            known = bool(item) and group in GROUPS and group not in NOT_STRICT
        if not known:
            return "no row is named `%s`" % row["row"]
        if row["grade"] not in HAND_MISS:
            return "grade `%s` is none of: %s" % (row["grade"], ", ".join(HAND_MISS))
        import children  # the one home of the child list
        path = os.path.join(parent, "docs", "children.txt")
        try:
            names = [name.casefold() for name, _ in children.parse(path, children.read_lines(path))]
        except children.Refused as err:
            return "the child list cannot be read: %s" % one_line(err)
        if row["repo"].casefold() not in names:  # `all` is no child either
            return "repo `%s` is not in docs/children.txt" % row["repo"]
        if not full_grant(row["grant"]):
            return "the grant needs a date, a time and his quoted words"
        paths = row.get("paths")
        if row["row"] != SHARED_ROW:
            return "`paths` is for `%s` only" % SHARED_ROW if "paths" in row else None
        if not (isinstance(paths, list) and paths and all(isinstance(p, str) and p for p in paths)):
            return "`paths` does not name the files it excuses"
        if row["grade"] != "partial":  # the item grades `partial`, so any other grade excuses nothing
            return "the grade of a `%s` row is `partial`" % SHARED_ROW
        return None

    def apply(self, key, grade, finding, row):
        """`row`, the (class, line) of item `key` at `grade`, or the `excepted` row that replaces its miss."""
        if row[0] != "miss":
            if row[0] == "unknown":
                self.unread.add(key)
            return row
        self.missed.add(key)
        if key == SHARED_ROW:
            hits, count = shared_hits(finding)
            self.printed = hits, count == "total: %d" % len(hits)
        for rule in self.rows:
            if rule["row"] == key and rule["grade"] == grade and (key != SHARED_ROW or shared_within(finding, rule["paths"])):
                note = "grant %s" % grant_date(rule["grant"])
                gone = [p for p in rule.get("paths", ()) if p not in shared_hits(finding)[0]]
                if gone:
                    note += "; listed, not printed: %s" % ", ".join(gone)
                return ("excepted", "excepted: %s (%s)" % (row[1], note))
        return row

    def own_rows(self):
        """The misses of the list itself: each faulty row, and each stale row of this child."""
        lines = ["%s%s" % (EXCEPTIONS_FILE, fault) for fault in self.faults]
        for rule in self.rows:
            key = rule["row"]
            group = key.partition(": ")[0]
            if group in self.unread_groups:
                continue
            answers = {path: self.picked[path] for path in rule.get("paths", ()) if self.picked[path]}
            kept = key == SHARED_ROW and (any(answer.endswith((" wide", "no rule")) for answer in answers.values())
                                          or "test-pick: select-failed" in self.unread)
            if not kept and key not in self.missed | self.unread:
                lines.append("%s: `%s` passes in %s, so delete the row" % (EXCEPTIONS_FILE, key, self.repo))
                continue
            for path, answer in answers.items():
                if answer.endswith(" wide"):
                    continue
                if answer == "no rule":
                    lines.append("%s: `%s`: no rule names a test for `%s`, so add it to the picker's map"
                                 % (EXCEPTIONS_FILE, key, path))
                    continue
                now = "is gone" if answer == "gone" else "picks %s of %s now" % tuple(answer.split()[0].split("/"))
                lines.append("%s: `%s`: `%s` %s, so take it out of the row" % (EXCEPTIONS_FILE, key, path, now))
        return [("miss", "exceptions: miss - " + line) for line in lines]

    def use_lines(self):
        """The line that names the wide files of the shared row that the `shared` line does not print, or none. A cut
        `shared` line hides files, so it proves no file untouched."""
        hits, whole = self.printed
        quiet = ["%s %s" % (path, answer.split()[0]) for path, answer in self.picked.items()
                 if answer and answer.endswith(" wide") and path not in hits]
        return (["exceptions: in use - %s: %s (no recent change)" % (SHARED_ROW, ", ".join(quiet))]
                if quiet and whole else [])


def grant_date(grant):
    """The date, with its time and zone where given, of a grant's text; or None."""
    found = re.search(r"\b(\d{4}-\d{2}-\d{2})(?: \d{1,2}:\d{2}(?: [A-Z]{2,4}\b)?)?", grant)
    if not found:
        return None
    try:
        datetime.date.fromisoformat(found.group(1))
    except ValueError:
        return None
    return found.group(0)


def full_grant(text):
    """True when `text` cites a grant: a real date, a time and quoted words. An exception row and a pin comment use it."""
    return bool(grant_date(text) and re.search(r"\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}", text) and re.search(r'"[^"]+"', text))


def shared_hits(finding):
    """(the files a `shared` finding prints, its `total: N` words)."""
    listed, _, count = finding.removesuffix(" (pick_check.py)").rpartition("; ")
    return [hit.rpartition(" ")[0] for hit in listed.split(", ")], count


def shared_within(finding, paths):
    """True when every file a `shared` finding prints is in `paths`. A cut list hides files, so it is never within."""
    hits, count = shared_hits(finding)
    return count == "total: %d" % len(hits) and all(hit in paths for hit in hits)


def main_strict(argv):
    """The strict mode: `strict <root>`. Exit 0: every row passes. 1: a miss. 2: no miss, and a row unread."""
    global RETIRED_WHOLE_TREE
    if len(argv) != 1 or argv[0].startswith("-") or not os.path.isdir(argv[0]):
        print("usage: compliance_probes.py strict <child root>", file=sys.stderr)
        return 2
    root = os.path.abspath(argv[0])
    done = git_ok(root, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}")
    base = done.stdout.decode().strip() if done and done.returncode == 0 else ""
    rows = strict_child(root)  # read before a probe runs the child's own code
    repo = layout.repo_name(root)  # the child's own GitHub origin, or None
    if not base:
        rows.append(("unknown", "base: unknown - the child has no origin/main to read added lines against"))
    else:
        count = git_ok(root, "rev-list", "--count", "HEAD.." + base)
        lacked = count.stdout.decode().strip() if count and count.returncode == 0 else ""
        if lacked != "0":
            rows.append(("unknown", "head: unknown - HEAD is behind origin/main by %s commit(s)" % lacked if lacked
                         else "head: unknown - git cannot count the commits of origin/main that HEAD lacks"))
    exceptions = Exceptions(repo)
    try:  # read before a probe runs the child's own code, which can rewrite the scorecard
        hand, notes, read_rows = strict_hand(root, repo, exceptions)
    except Exception as err:
        hand, notes, read_rows = [("unknown", "hand: unknown - %s" % one_line(repr(err)))], [], 0
    rows += hand
    if any(line.startswith("hand: unknown") for _, line in hand):
        exceptions.unread_groups.add("hand")
    before, bytecode = dict(os.environ), sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True  # a probe's late import writes no cache either
        for name in ("BASE_SHA", "HEAD_SHA", "GITHUB_EVENT_PATH", "FACTS_REPO", "FACTS_FIXTURE", "GITHUB_REPOSITORY"):
            os.environ.pop(name, None)
        os.environ["PR_BODY"] = ""  # set and empty: `aligned` reports its gap as a miss, not an unread body
        if repo:
            os.environ["FACTS_REPO"] = repo
        if base:
            os.environ["BASE_SHA"] = base
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"  # a probe that runs the child's code leaves no cache in its tree
        PICK_ALSO.clear()
        PICK_ALSO.update(exceptions.picked)
        PICK_EVERY[:] = ["--every-code-file"]
        warnings = []
        RETIRED_WHOLE_TREE = True
        for group in GROUPS:
            if group in WARNING_GROUPS:
                exceptions.unread_groups.add(group)  # its rows are not judged, so no exception row of it is stale
                warnings += ["warning: " + line for _, line in strict_group(group, root)]
            elif group not in NOT_STRICT:
                rows += strict_group(group, root, exceptions, lag_left_out(root, rows) if group == "lag" else None)
        rows += strict_copies(root)
        rows += strict_agents(root)
    finally:
        RETIRED_WHOLE_TREE = False
        exceptions.picked.update(PICK_ALSO)
        PICK_ALSO.clear()
        PICK_EVERY.clear()
        os.environ.clear()
        os.environ.update(before)
        sys.dont_write_bytecode = bytecode
    rows += exceptions.own_rows()
    notes += warnings + exceptions.use_lines()
    for line in [line for _, line in rows] + notes:
        print(line)
    rows = [row for row in rows if row[0] not in UNCOUNTED]  # shown above, and neither a miss nor an unknown
    misses = sum(1 for kind, _ in rows if kind == "miss")
    if misses:
        last, code = "fail - %d miss(es), %d unknown" % (misses, len(rows) - misses), 1
    elif rows:
        last, code = "unknown - 0 misses, %d unknown" % len(rows), 2
    else:
        last, code = "pass - 0 misses, 0 unknown, %d read by hand" % read_rows, 0
    print("strict: %s; child %s, parent %s" % (last, glossary_commit(root) or "unknown",
                                               glossary_commit(os.path.dirname(HERE)) or "unknown"))
    return code


def main(argv):
    # A Facts label may hold a character cp1252 cannot write; print would raise after the group line and name no item.
    utf8_streams.force_utf8_streams()
    if argv and argv[0] == "lines":
        return main_lines(argv[1:])
    if argv and argv[0] == "strict":
        return main_strict(argv[1:])
    if argv and argv[0] == "parent":
        return main_parent(argv[1:])
    mode = argv.pop() if len(argv) == 3 and argv[2] in ("--report-only", "--merge-check") else None
    # A root that is an option or no folder is refused: scorecard would write under the cwd.
    if len(argv) != 2 or argv[0] not in (MERGE_CHECKS if mode == "--merge-check" else GROUPS) or argv[1].startswith("-") or not os.path.isdir(argv[1]):
        print("usage: compliance_probes.py {%s} <child root> [--report-only | --merge-check]\n"
              "       compliance_probes.py strict <child root>\n"
              "       compliance_probes.py parent <claude-settings root>" % ",".join(GROUPS), file=sys.stderr)
        return 2
    root = os.path.abspath(argv[1])
    if mode:
        return (merge_check if mode == "--merge-check" else report_only)(argv[0], root)
    try:
        return GROUPS[argv[0]](root)
    except CannotRun as err:
        print("%s: unknown - %s" % (argv[0], err))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
