# compliance-check probes

Run each from the child's root. `$P` is the parent clone. `$PY` is the Python to use: set it
first with `PY=$(command -v python3 || command -v python)`, since macOS has no `python` and some
hosts have no `python3`. A probe that cannot run is `unknown`. Every probe reads only, except `test-pick`, which runs the child's own `select`.

## Parent lints that accept a child path

| Lint | Command | Reads |
| --- | --- | --- |
| `ste_lint.py` | `$PY $P/lint/ste_lint.py --fail-on error --quiet <child *.md>` | STE errors in child prose |
| `check_record_slugs.py` | `$PY $P/lint/compliance_probes.py slugs <child root>` | a record slug over 32 characters; a line added to the old notes file |
| `check_agent_models.py` | `$PY $P/lint/check_agent_models.py .claude/agents/*.md` | in agent files: a Haiku model, a missing `model:` pin or one that differs from its role's row, a wrong or missing `effort:`, an MCP tool the agent may not reach, and a fixed model name in the text. A child that tracks no `.claude/agents/*.md` is n/a: do not run it |
| `check_silent_undo.py` | `$PY $P/lint/check_silent_undo.py --repo . --history --window 0` | lost lines and reversals on main |

The `slugs` group calls `check_record_slugs.py` on the child's root. It reads the child's own record folders and notes folder.
Each long slug is one gap, one already on main too. The child CI run takes `--merge-check`: it fails only on a long name that the change adds, and warns on the rest.
A change that touches an old long name shortens it and re-points its cites.
The old notes file takes deletes only: each line added or edited after the child's first one-file note landed is one gap.
No `origin/main`, a shallow clone beside an old notes file, or a failed git read is `unknown`. No record and no note is `n/a`.

These lints read the parent tree only, and cannot target a child: `rule_audit.py`,
`check_landed_dirs.py`, `check_unknown_reads_contract.py`. `report_guard.py`
is a hook: it already runs in the child's sessions. `ruling_census.py` reads
session transcripts, not a repo.

## Probes per group

| Group | Probe | In shape when |
| --- | --- | --- |
| Outcomes | Read the child `CLAUDE.md` and README first screen. Run `ste_lint` on both | rules name the person served; README passes `fresh-prose`; no line of `CLAUDE.md` states a fact about merges, session roles or CI triggers that claude-settings or the child's own workflows have changed <!-- hand:readme-serves-person --> |
| Outcomes | `$PY $P/lint/compliance_probes.py restates .` reads the child's rule files for a unit that copies a claude-settings record (Restates, below); read each hit in its file | exit 0. A line names a record, such as claude-settings `standing-merge-grant`, and adds only what applies to this repo <!-- probe:restates --> |
| Outcomes | read each line of `CLAUDE.md` and `.claude/rules/*.md`; look for a check per local rule; list the repo's own hooks, guards, timers and loggers | each local rule names its hook, test or CI step, or says why it has none, in the rule or in a record that it names. No rule is explained in a paragraph, and none says a shared rule in other words. Each hook or guard names a record with the mistake and the harm. No log or measure runs on every tool call. Each timer and logger names who reads its result, and a Cost line in a record pins each count with a test or says unmeasured (Local rules, below) <!-- hand:local-rule-checks n/a --> |
| Outcomes | `$PY $P/lint/compliance_probes.py supersede .` reads the files that `restates` reads for text that departs from a shared rule, and each tracked `.md` for a dead `rule:<id>` cite (Supersede, below); read each hit in its file | exit 0. A departure passes when its paragraph or list item says "known exemption" and names a live `rule:<id>` <!-- probe:supersede --> |
| Roles | `git log -40 --format='%h %s%n%b' origin/main` | each product change has a test commit before it, or a `Red-run:` line that names a run <!-- hand:tests-first --> |
| Roles | `grep -snE -e 'SUBAGENT_MODEL' -e '_agentCapUntil' .claude/settings.json .claude/settings.local.json` | no hit, read as `pass - n/a: no raise`; or a raise of the agent model whose `_agentCapUntil` is in the future and at most 24 hours ahead <!-- hand:model-raise n/a --> |
| Parallelism | `git worktree list`; `grep -n worktrees .gitignore` | work runs in worktrees; `.claude/worktrees` is ignored <!-- hand:lane-worktrees --> |
| Parallelism | `$PY $P/lint/compliance_probes.py lanecap .` reads each brief and plan for a lane cap (rule parallelism-no-guessed-lane-cap); read each hit in its file | exit 0. A cap the owner named passes: the probe passes a line that cites its source, `(owner, ...)` or the owner and a date, and a cap inside a pair of quotes. A brief or plan that cannot be read is named, and is unknown (exit 2) unless a cap is found <!-- probe:lanecap --> |
| Shared trees | `$PY $P/lint/compliance_probes.py hooks $P` prints the diff of the live `settings.json` hooks (`$CLAUDE_CONFIG_DIR/settings.json` when set and not empty, else `~/.claude/settings.json`) against the parent clone's (Hooks, below); a clone with no `settings.json` is n/a. For in shape and out, the line after the verdict names the trusted copy and the live file read: `trusts: clone (<root>/settings.json); live (~/.claude/settings.json) is the copy checked`, or `live (<dir>/settings.json)` when the variable is set | exit 0. The live hooks equal the clone's, less `SessionStart` <!-- probe:hooks --> |
| Shared trees | `$PY $P/lint/compliance_probes.py hookpaths .` reads the child's tracked `.claude/settings.json` for a hook command that runs a repo script by a relative path | exit 0. Each repo script is anchored with `"$CLAUDE_PROJECT_DIR"`. A hook that reads the tree it sits in runs through `run-hook.sh` (Hook runner, below) <!-- probe:hookpaths --> |
| Shared trees | `$PY $P/lint/compliance_probes.py start-hooks .` reads each `SessionStart` hook of the child's tracked `.claude/settings.json` and `settings.local.json`, and the script that it runs. A warning group: `strict` prints its findings as `warning:` lines and counts none (decision `strict-run`) | exit 0. A hook that installs or sets up beside `session-setup` has a script that a decision record of the child names, with the step and why the two shared files cannot do it (decision `worktree-setup-is-per-repo`). A hook that only reads or prints passes <!-- probe:start-hooks --> |
| Shared trees | `$PY $P/lint/compliance_probes.py lifts .` reads the child's tracked `.claude/settings.json` and `settings.local.json` for a setting, an `env` name or a hook that lifts a guard | exit 0. No `disableAllHooks`, no `bypassPermissions` or `acceptEdits` mode, no allow entry for every Bash command, no `autoMode`, no `env` name that our settings.json sets or a guard reads (a name the system or runner owns is none), and no hook that answers allow. A hook script that is no tracked file is unknown. A known exemption passes as for `supersede`, when it names the key, or the hook's script <!-- probe:lifts --> |
| CI | `$PY $P/lint/compliance_probes.py ci .` reads the child's workflow with an `all-jobs-passed` job, and for `edited-tests`, `hang-stop`, `group-clash`, `action-pins`, `checkout-creds`, `pipe-exit` and `fetch-depth` every tracked workflow | exit 0. Items `pull-request`, `draft-skip`, `group-clash`, `queue-ready`, `rollup`, `edited-tests`, `shared-checks`, `scope-flag`, `hang-stop`, `action-pins`, `checkout-creds`, `pipe-exit` and `fetch-depth` pass; `edited-tests` may be n/a. A private repo with CI off may wait for compliance, and strict counts that wait as a miss <!-- probe:ci --> |
| Test-pick | `$PY $P/lint/compliance_probes.py test-pick .` runs the `ci-hygiene` test-pick check on the child (Test pick, below) | exit 0 <!-- probe:test-pick --> |
| Git | `$PY $P/lint/compliance_probes.py stale-cites .` reads the child's tracked `.md` files for a cite that no longer holds | exit 0. No line anchor is past its file, and no cite names a file that moved <!-- probe:stale-cites --> |
| Git | `$PY $P/lint/compliance_probes.py artifacts .` reads the child's decisions, debts and roadmap steps | exit 0. No decision or debt holds a bare artifact link or an unregistered `artifact:<id>` <!-- probe:artifacts --> |
| Building | `$PY $P/lint/compliance_probes.py lists .` reads the child's product `.py`, `.json` and workflow files | exit 0. No list or value is spelled by two of them (rule `building-one-home-per-capability`) <!-- probe:lists --> |
| Shared trees | `.claude/launch.json`, dev scripts, `git ls-files '*playwright*.config.*'`, dev server config | each checkout can set its own port and data; each `webServer` has reuse off or absent, or on (any value that can be true, such as `!process.env.CI`) with a wired `globalSetup` that refuses another checkout; port strict (`--strictPort` or `strictPort: true`); no Playwright config: n/a <!-- hand:own-ports-data n/a reads: * :!*.md --> |
| Git | `gh api "repos/{owner}/{repo}/pulls?state=closed&per_page=20"` (read `merged_at`); `git log --first-parent --no-merges --oneline -20 origin/main`; `git grep -nE -e 'gh pr merge' -e 'enablePullRequestAutoMerge' -e 'pulls/[^ ]*/merge' -- ':!*.md'`, tests aside | `main` moves only by PR, and no workflow or script merges a PR or arms auto-merge outside the merge tool. One that does passes only where a record of the child quotes the owner's ruling for it <!-- hand:main-by-pr --> |
| Git | `gh api repos/{owner}/{repo}/rules/branches/main` first, then `gh api repos/{owner}/{repo}/branches/main/protection`; `merge.requiredChecks` in `.github/stamp.json` | deletion and force-push of `main` are each blocked: by a `deletion` and a `non_fast_forward` rule, or by classic protection whose `allow_deletions` and `allow_force_pushes` are false (decision main-branch-protection). A `main` that lacks either block is a gap. A 404 on the second read means that there is no classic protection. A 403 is unknown. `arrives.md` says who writes the fix. `requiredChecks` is `"first-proof"` (CI is live on the base), `"none"` (it runs no CI) or `"protection"` (GitHub holds the list). When it is a list, and GitHub names a list that is not empty, the two are equal, else `merge` refuses. No `stamp.json`: no comparison <!-- hand:branch-protection --> |
| Git | records folders, and `$PY $P/lint/compliance_probes.py slugs <child root>` | one file per record, one folder per kind, no slug over 32 characters <!-- hand:record-files n/a reads: *.md docs .claude --> |
| Git | a repo that keeps decision or debt records: `git ls-files docs/records.md`; `git check-ignore docs/records.md`; `grep -rn 'claude-settings/actions/pages@' .github/workflows`; `merge.keepBranches` and `merge.ignoreChecks` in `.github/stamp.json` | the records page is on the branch `pages`, not in the tree (decision records-index-at-merge): the page is untracked and ignored, a workflow named `pages` calls `actions/pages` on each push to the default branch, and, where `stamp.json` exists, both keys name `pages`. No record: n/a (a repo with no record needs only the ignore line). To fix a gap: Records page, below <!-- hand:records-page n/a reads: *.md *.gitignore .github --> |
| Git | `check_silent_undo.py --history --window 0`, in the background: it can take over 10 minutes on a long history, and a run that does not end is unknown | no unjudged hit. Run it with no range: a range `A..HEAD` hides hits, since `history()` reads only the commits in it. One decision record of the child, with its `Kind: process` and `Home:` lines, or one note in the child's notes folder, holds one verdict line per hit, named by its commit. One line may cover a whole commit only when that commit deleted those lines on purpose and each of its hits was read. The reading quotes it as `path:line`. A hit that lost wanted work is a gap until its verdict names the commit that restored it. A later reading judges every hit that has no verdict line, whatever its date. <!-- hand:silent-undo --> |
| Verification | `ci-hygiene` skill on `.github/workflows/` | no top finding <!-- none --> |
| Verification | `grep -l -e labeled -e unlabeled .github/workflows/*.y*ml`; for each file it names, read its `concurrency:` group | a workflow whose `pull_request` types include `labeled` or `unlabeled`, with a workflow-level group and `cancel-in-progress: true`, passes when its group key sends label runs to `github.run_id` and every other event to the ref, or when its types leave both actions out (`skills/ci-hygiene/SKILL.md`, step 4). A key that splits other events by action fails. A group that is not workflow-level, or has no `cancel-in-progress: true`, and a file with neither word are `n/a` <!-- hand:label-runs n/a reads: .github --> |
| Verification | `$PY $P/lint/compliance_probes.py suites .` reads each tracked `test_*.py` and `*_test.py`, each `.py` that a command starts with `python`, and the commands of workflows, actions, Makefiles, shell scripts and package.json scripts (decision `zero-cases-fail`) | exit 0. No test file that `python` starts lacks `unittest.main()`, each file without it is loaded by a runner that fails zero cases, and no `--pass-with-no-tests` or `passWithNoTests` is set <!-- probe:suites --> |
| Verification | `$PY $P/lint/compliance_probes.py playwright .` reads workflows, actions, Makefiles, shell scripts, Dockerfiles, justfiles, Taskfiles, dev container files and package.json scripts | exit 0. No Playwright install runs apt (`--with-deps`, `install-deps`); a repo that does moves to `actions/playwright-setup` (decision one-browser-setup-no-apt, one shared Playwright setup). A file it reads that cannot be read is named, and is unknown (exit 2) unless an apt install is found <!-- probe:playwright --> |
| Verification | `$PY $P/lint/compliance_probes.py fixed-wait .` runs `lint/find_time_pinned.py` on the whole tree and lists each file with a fixed wait. A warning group: `strict` prints its findings as `warning:` lines and counts none (decision `strict-run`) | exit 0. No file that the finder reads holds a `sleep`, an `elapsed-assert`, a `retry` or a `ui-wait` (a UI wait whose bound is not `UIWait.hang`) (its docstring names the kinds it reads; PowerShell and YAML are not among them). A hang guard and a line kept by `time-pinned-ok: <reason>` pass <!-- probe:fixed-wait --> |
| Git | `$PY $P/lint/compliance_probes.py secrets .` reads each tracked file's name and text; it prints a path and a line number, never the text | exit 0. No secret file name, and no private key with a body (decision `public-paths-no-scrub`) <!-- probe:secrets --> |
| Shared trees | `$PY $P/lint/compliance_probes.py scripts .` reads tracked scripts, Makefile recipes, package.json scripts and `run:` blocks | exit 0. No browser launch without the mock keychain (read in JavaScript and Python scripts only), no machine-wide kill, no recursive delete of a relative path after a `cd`. That delete is not read in a `run:` block. bash runs a block with `-e` by default. That stops the block on a `cd` that fails as a line of its own, but not on a failed `cd x && make` with `rm -rf out` on the next line (debt `child-rm-after-cd`) <!-- probe:scripts --> |
| Git | `$PY $P/lint/compliance_probes.py markers .` reads the files of HEAD | exit 0. No file holds a full triplet of conflict markers (decision `commit-refuses-conflict-markers`) <!-- probe:markers --> |
| Tokens | `$PY $P/lint/compliance_probes.py map .` runs the `plain-english-map` check on a child that tracks `map.config.json` | exit 0, or n/a with no `map.config.json`. No node or typescript is unknown <!-- probe:map --> |
| Verification | list the screens, if any, and the sizes and themes they ship in. Read `$P/docs/design/checklist.md` for each. Run `$P/lint/label_once.py` on each page that `bin/shoot` writes | a check per screen that draws it at its sizes and themes. A check that only a Mac can run counts (Mac checks, below). No label or status word shows twice on a page: each hit of `label_once.py` is judged, and a screen that `bin/shoot` does not write, such as an iPhone one, is read for it in its picture <!-- hand:screen-checks n/a --> |
| Verification | find each write that a screen sends: `git grep -nwE -e POST -e PUT -e PATCH -e DELETE -- '*.ts' '*.tsx' '*.js' '*.jsx' '*.mjs' '*.vue' '*.svelte' '*.html' '*.swift'`, tests and code that runs on the server aside. Follow each one to the presses that call it, and read what the screen does while the write is out | each press passes `ux-act-shows-at-once` and `ux-wait-has-reason` (`$P/docs/design/principles.md`, Saves and speed). A flag such as `busy` that drops or refuses the next press while a save is out is a gap, also on a screen with a line of saves. The gap says how many presses wait with no reason, of how many, and names the screens where the person repeats the act most first. A child whose screens send no write is n/a <!-- hand:presses-never-wait n/a warn reads: * :!*.md --> |
| Verification | search the tests for one that holds or refuses a save (`page.route`, a held promise, a stubbed `URLProtocol`), and read what it asserts | for each app, web and phone, a test holds each of `ux-act-shows-at-once`, `ux-saves-keep-order`, `ux-refused-save-returns`, `ux-saved-means-saved` and, where an act offers Undo, `ux-undo-reaches-unsent`. `$P/docs/design/saves.md` holds the test to start from. The gap names each rule with no test. A child whose screens send no write is n/a <!-- hand:save-tests n/a warn reads: * :!*.md --> |
| Verification | search the tests for one that counts the database calls of a route at two data sizes, and read its list of allowed routes | a test holds `ux-route-trips-budgeted` for each route that a screen reads. The gap names each route that the test leaves out, and each route that its list allows to grow, with both counts. A child with no database of its own is n/a <!-- hand:route-trips n/a warn reads: * :!*.md --> |
| Verification | search the tests for one that lists the requests of a screen as it opens, and read what makes it fail | a test holds `ux-screen-requests-budgeted` for each screen. A test that fails only on two reads out at once lets a later repeat pass, and is a gap. The gap names each screen that the test leaves out. A child with no server of its own is n/a <!-- hand:screen-requests n/a warn reads: * :!*.md --> |
| Verification | `git grep -n sleep` in the CI files and tool scripts that `WAITER_FILES` names (`lint/compliance_probes.py`), tests aside; read each hit in its file and judge it | no waiter loop. A loop that sleeps to wait on a condition is a waiter. A lone delay is not <!-- hand:waiter-loops reads: * :!*.md --> |
| Verification | list what gives a verdict in the child: each script or hook that CI, a git hook, a Claude hook or a make target runs to judge the repo, a service or a build; each script that repairs a broken state; and each scanner of source text (tests that scan through one helper are one check, and the tests that search raw source with no such helper are together one more, each cited by its `path:line`). Read each one and its cases | a failed read is never a pass. A scanner of source has a case for each trap. An allow list is no copy. A case shows the check red. A printed remedy never names the forbidden target. A script that repairs a broken state runs without that state. A test that scans source is read for the scanner point alone. The reading cites one line of each check (Own checks, below). None: n/a <!-- hand:own-checks n/a --> |
| Verification | search the tests for calls that write to the system temp folder (`mkdtemp`, `mktemp`, `mkstemp`, `gettempdir`, `TemporaryDirectory(`, `NamedTemporaryFile`, `TemporaryFile(`, `tmp_path`, `tmpdir`, `TMPDIR`, `/tmp/`, `NSTemporaryDirectory`, `temporaryDirectory`). Date each with `git blame` | decision `test-temp-standard`: each test run writes in one run folder and removes it, and a test proves the sweep (an old sibling folder goes, a new one stays). A call outside the run-folder helper is a gap when that call's line dates from 2026-10-23 or later. A repo with older calls only owes no helper yet. No test writes a temp file: n/a <!-- hand:test-temp-files n/a --> |
| Verification | read each direct dependency that is pinned below the newest version of today, in each dependency file | a pin that was a major version behind on the day it was written says why, beside it or in a record (rule `verification-newest-that-passes`). For a version `0.x`, the second number counts as the major one. A range counts by the version that it starts at. A smaller lag, and a pin that only aged since, are no gap (decision `dependabot-security-only`). No dependency file: n/a <!-- hand:old-pins n/a --> |
| iOS | the rows marked `by hand` and the section Test shapes of `$P/skills/ios-apps/SKILL.md`; each Makefile target and tracked script that boots, creates or tests on a simulator | the app keeps each of those rows and shapes. Each target or script that uses a simulator goes through `sim-test`, or refuses to run outside GitHub Actions (decision `sim-test-is-the-one-boot-path`); a workflow job on a GitHub Mac is exempt, and a script that only such a job runs still refuses elsewhere. Quote each one. No iOS app: n/a <!-- hand:ios-by-hand n/a --> |
| Tokens | read the child `CLAUDE.md` section by section, and the front matter of each `.claude/rules/*.md` | a section that matters only under one folder is a path-scoped rule, unless a session needs it before its first file read (rule `tokens-folder-rules-load-by-path`) <!-- hand:folder-rules n/a --> |
| Building | `git ls-files ':(icase)*test*'` against product files | each product module has a test <!-- hand:module-tests n/a reads: * :!*.md --> |
| Building | designs in `docs/` or `plans/` with no record; each screen, setting and command that is built | each design has a record, or is marked abandoned. A route or a menu entry leads the user to each screen and setting, and a make target or a line in the README names each command <!-- hand:design-records n/a --> |
| Speak plainly | `` grep -rnE -e "\bD-?[0-9]+\b" -e "\b[Dd]ecision [a-z0-9]+(-[a-z0-9]+)+" -e "\brecord [a-z0-9]+(-[a-z0-9]+)+" -e "\bD ?\`[a-z0-9]+(-[a-z0-9]+)*\`" --include=*.md . `` finds numbered ids (D12, D-570), keyword cites (Decision draft-until-reviewed) and a D before a backtick slug. `grep -rnwF -f <(basename -s .md docs/decisions/*.md) --include=*.md .` finds bare slugs. `grep -rnE -e "#[0-9]+\b" -e "\b[Ll]ane [0-9]+\b" -e "\b[0-9a-f]{7,40}\b" --include=*.md .` finds PR, issue, lane and commit ids (skip hex words with no digit). `git grep -nE -e 'docs/decisions/[A-Za-z0-9._-]+\.md' -e 'docs/debts/[A-Za-z0-9._-]+\.md' -e 'docs/notes/[A-Za-z0-9._-]+\.md' -e 'claude\.ai/(code/)?artifacts?/'` finds records cited by path or link | each cited id has a short plain name beside it. In Markdown and in comments, a record is cited by its id, never by its path or its link (rule `git-cite-by-id`). A record's own `Home:` or `Plan:` line, a `# reads:` line of a test and the old notes file are no cites <!-- hand:cited-id-names --> |
| Speak plainly | search the child's code and workflows for a model call or a bot that writes text a person or an agent reads (`claude -p`, an Anthropic API or SDK call, `claude-code-action`) | each one holds the writing rule (rule `output-write-in-ste`) in its prompt, so the writer sees the rule before it writes. No `claudeMdExcludes` entry in the child hides the shared `CLAUDE.md`. This asks only that the rule is shown. No text is graded. No such call: n/a <!-- hand:writing-rule-shown n/a warn --> |
| Output | `ste_lint` totals on the child's `*.md` | 0 errors <!-- hand:child-prose-ste reads: *.md *.ste.json *.ste.toml .ste-lint-exclude .github --> |
| Output | the Design probe's `ui copy` item: `lint/ste_lint.py` reads the text of each app screen file. CI's STE step reads the changed ones | `ui copy` is `pass` <!-- probe:design --> |
| Style | none: `output-styles/shiv-stylisms.md` governs replies, a session act | `n/a (session)` <!-- none --> |
| Reports | none: `report_guard.py` covers it | `parent-covered` <!-- none --> |

Each probe prints its group line first, then its item lines, the order the scorecard step writes.

## Local rules

- A local rule is a paragraph or list item that tells a session what to do in that repo. It needs no `rule:` anchor. It sits in a tracked file: a `CLAUDE.md` of any folder (`.claude/CLAUDE.md` included), the root `AGENTS.md`, or a `.md` file at any depth of `.claude/rules/`.
- The reason holds what claude-settings' own map asks of its rules (`_note` in `lint/rule_mechanisms.json`). For a rule that a check could hold, it says what a hook or check would have to see. For any other rule, it says why only judgment can apply it. Several rules may share a reason that is true of each. `None enforces it yet` alone is no reason.
- The reading checks the reason against the repo: one that is no longer true is a gap. It checks a named hook, test or CI step too: one that is gone, or that nothing runs, is a gap.
- No rule is explained in a paragraph (rule `speak-never-explain-in-paragraph`). The rule stands in a few short sentences, and its history and reasons sit in the record that it names.
- A local rule on pushes, drafts, merges or names of workflow things is read beside the shared rule, and the reading quotes both. One that says the shared rule in other words is a gap: it names the shared rule instead. One that departs from it passes only as the `supersede` probe asks (Supersede, below).
- Each hook or guard of the repo's own names a record with the mistake that it stops and the harm (rule `building-guard-needs-mistake-or-grant`), or quotes the owner's ask for it.
- No log or measure runs on every tool call, and each timer and logger names who reads its result. A Cost line in a record pins each file and count with a test, or says unmeasured (rule `outcomes-mechanize-rules`). `$PY $P/lint/check_cost_pins.py --root .` lists candidates: a title that opens with "Cost" and a saving are false alarms.

## Own checks

One no is a gap, with the path of the check.

1. A read that fails ends as unknown or red, never as pass (rule `verification-report-unknown-reads`). Read what the check does on a missing file, a failed request, a git error and an empty base. `except OSError: return []` ahead of a pass line is a no.
2. A scanner of source code uses the language's own parser where the repo has one, else one pass that reads strings and comments together. Either way it has a case for each trap: a comment opener in a string, a template literal of several lines, a lone quote in text (rule `building-scanner-respects-strings`).
3. An allow list points at the constant that the code emits, never at a copy (rule `building-allow-list-is-the-constant`). Another list that is copied says why a pointer cannot work, and a check keeps the two equal (rule `building-one-home-per-capability`).
4. A case shows the check red on the defect that it is there for (rule `verification-trust-guard-after-red`).
5. The remedy that a refusal prints never names the forbidden target (rule `git-remedy-never-names-target`).
6. A script that repairs a broken state runs without that state (rule `verification-recovery-independent-of-state`).

## Layout

`$PY $P/lint/compliance_probes.py layout .` reads `lint/layout.json` through
`lint/layout.py`, its one home, plus the child's extras file. Never copy a path from them.

| Line | Means |
| --- | --- |
| `folder <path>/: neither a layout kind nor an extra` | a folder no kind and no extra names. A legacy record folder says where it moves |
| `missing core kind <kind>: <path>` | a core kind of the layout that the child lacks |
| `<path>: gap - holds many records` | a `<record folder>.md`, or a record file with two or more level-one headings outside front matter, fenced code, HTML comments and `<pre>` blocks. Names are compared in lower case |
| `.claude/layout-extras.json: gap - <why>` | a `shared-resources` entry that `layout.shared_resources` refuses, or a `holds` path that the owner repo lacks. Another repo's paths are not judged. No GitHub origin is unknown |
| `layout: not rolled out` | the child has no extras file, or its file lacks `"rolled-out": true`. Its record folders are then read at the old paths, so its `docs/decisions` is not read. Not a fail. Each line carries `preview` and no grade, for the roll-out lane |

Exit 0: in shape or not rolled out. Exit 1: out. Exit 2: unknown. Each top-level dot folder, and
Claude Code's own folders in `.claude/`, count as tool folders, not repo choices, so they pass.
The probe reads tracked files only, so an untracked folder is not there.

A child with a waiting page keeps a copy of its text on its record branch. `missing waiting copy: <path>` (exit 1) says
that the branch has none. `unknown - waiting copy: no record branch` says that this clone has no such branch: run the check in a clone that holds every branch.

## Design

`$PY $P/lint/compliance_probes.py design .` grades each item on its own line, against `docs/design/`
(`checklist.md`, `layout.md`, `tokens.md`). A child with no screen files is `n/a`.

| Item | Pass when |
| --- | --- |
| screens named | `.claude/shoot.json` lists its routes, and `bin/shoot` would accept the file |
| sizes named, themes named | `shoot.json` names them, or takes shoot's default (1440, 820 and 390; light and dark), the house sizes |
| screenshot command | `shoot.json` exists, so the shared `bin/shoot` runs (decision shoot-is-one-shared-command, one shared screenshot command). The repo's own command is `partial`. Beside `shoot.json`, an own command that takes the picture itself (`.screenshot(`, `--screenshot`, `screencapture`, `playwright screenshot`, `simctl io <device> screenshot`) is `partial`. The repo's own command also includes a workflow `run:` line with one of the last two, and a `package.json` script that runs one of them or starts an own file that takes a picture; a wrapper of the shared shoot, or a server it uses, passes. A `package.json` or own script that cannot be read is `unknown` |
| iphone pictures | a root `.claude/screens-ios.json` is one that `bin/screen-check` accepts. With no such file there is no line |
| token file | one token source (`tokens.*`, `design-tokens.*`). A test file, and a file that says it is generated, do not count. A file that says another file is generated from this file is a source |
| ui copy | `ste_lint` reads every app screen file (`screen_files` in `lint/ui_suffixes.py`) with 0 errors. An error is `gap`. A file it cannot read, or a kind with no reader, is `unknown`. In plain `.js` and `.ts` it reads the string that a text sink takes (`textContent`, `innerText`, `placeholder`, `title`, `aria-label`, `setAttribute` of those), and no log line. An `.ste-lint-exclude` entry, a `.ste` `exclude`, `disable` or `enable` setting, or a `ste-disable` mark is one more `gap` line for each app screen file that it hides; one that hides documents, or no error, is none. A path that hides a plain `.js` or `.ts` file counts only where the file holds an error. A `.ste.json` or `.ste.toml` that cannot be read is `unknown`. A lock file, a `.min.` file, `dist/`, a vendored or installed copy and a file that says it is generated are no plain script. The `pass` line names the text no reader covers |
| own shared tool | no script outside tests takes the base name of `duo-fold`, `ios-ship`, `screen-check` or `shoot` (`COPIED_TOOLS` in `lint/compliance_probes.py`), with any extension, one `gap` line each. A script has a shebang, a shell suffix, or a script suffix in a `scripts/`, `tools/` or `bin/` folder. Known limit: a renamed copy passes. claude-settings, the tools' home, has no such line |

Then read `$P/docs/design/checklist.md` for each route in `shoot.json`, at each size and theme, and put the result in the
`screen-checks` reading. Edit no file for it.

### Mac checks

A check that only a Mac can run, such as one of an iPhone app screen or a widget, counts like any other. It draws the screen at the sizes and themes that the screen ships in, and it fails on a named fault. CI need not run it. One green run of the check as it is now, on a commit that holds the screen's present files, proves it. Until then the row is a gap, and a debt record names the screens that are left.

## iOS

`$PY $P/lint/compliance_probes.py ios .` grades each item on its own line, against the standard in
the `ios-apps` skill. A child with no iOS app (no `project.yml` for iOS, no `.xcodeproj`) is `n/a`.
Comments do not count. Exit 0: in shape or n/a. Exit 1: a gap or a partial. Exit 2: unknown, with no gap. A needed
file that cannot be read is named, and each item that it could change is `unknown` unless its gap is already found.

| Item | Pass when |
| --- | --- |
| make targets | the Makefile has `phone`, `testflight` and `native-check` |
| ship path | `phone` calls `ios-ship install` and `testflight` calls `ios-ship testflight`, with no wrapper script. A Make variable counts by its value; only an unset `SHIP` or `IOS_SHIP` may stand unread. A Makefile that cannot be read, or a tool a variable names that cannot be resolved (`$(shell ...)`, or an unset one beside an `include`), is `unknown` |
| project file | no tracked `.xcodeproj`; XcodeGen writes it from `project.yml`. A tracked one is `partial` |
| kit package | a tracked `Package.swift` holds the app logic. None is `partial` |
| swift 6 | each project file sets `SWIFT_VERSION` 6, no `swift-tools-version` below 6, no language mode 5 |
| ci runner | each macOS image a workflow names, matrix values too, is the pinned image (`IOS_RUNNER`) or a larger runner of it, never `macos-latest`. A preview label `xcode-<N>` passes too when N is above the pinned Xcode major (`IOS_RUNNER_XCODE`) and one workflow comment block, or one decision record paragraph, holds the label and the word `SDK`. A valid `IOS_CI_EXEMPTION` form waives nothing here; a broken, untracked or unreadable one is a gap |
| ci checks | a pull-request workflow runs the package tests (when a package exists) and compiles the app. Only a command of a `run:` script counts, with its `env:` values put in, in a job and step that can run on a ready pull request with no label. A step name, an `echo`, `test-without-building`, and `xcodebuild -showsdks`, `-list`, `-showBuildSettings`, `-help` and `-version` compile nothing. A missing run is `unknown` when a workflow, its jobs or its steps cannot be read, when a command comes from an expression, or when the run sits behind an `if:` that is not read. A compile behind a test of the branch's name is `unknown`, on purpose. A private child with `merge.requiredChecks` "none" and no pull-request workflow is `known gap`. A workflow whose only `pull_request` type is `labeled`, with a named-label `if:` test on each job, is no pull-request workflow, here and for each other item that waits for compliance. A valid, tracked `IOS_CI_EXEMPTION` form waives the app compile only, and the item passes as `exempt: <sdk> (app compile waived)` only when the app compile is actually missing, else with its normal detail; the package tests and the pull-request workflow stay required. A broken, untracked or unreadable form is a gap |
| slow tests | no job that runs UI tests (`make ui-test`, `make native-check`, `sim-test`, or an `xcodebuild test` that covers a UI-test bundle by `-only-testing:` or the scheme's test targets, read from `project.yml`, or with none from the tracked `.xcodeproj` and its shared scheme file) can start on a push, a queue run or a pull request with no label. A run by hand or on a schedule passes, and so does a pull-request job whose `if:` is false when each named-label test (`contains(...labels.*.name, 'x')` or `github.event.label.name == 'x'`) is false. A UI command in the workflow's `env:` counts against each job not on a `ubuntu-` or `windows-` runner. A run, an `on:` or an `if:` the probe cannot read is a gap, and so is any other event. `paths:` filters are not read. One gap line per workflow |
| test diagnostics | each `xcodebuild test` or `test-without-building` run in a workflow, the Makefile, an `action.yml`, a tracked `*.sh` or `*.mk`, or a file whose first line is a shell shebang (no Python script) sets `-collect-test-diagnostics never`, so a failed test starts no `simctl diagnose` of up to 10 minutes. `sim-test` adds it; `build-for-testing` is no run. Named incident, landed 2026-10-29: Restyle and Duo each patched it alone |
| account ids | no `DEVELOPMENT_TEAM` in a project file, Makefile or workflow. An account key of `bin/ios-ship` in `tools/ios-ship.json` is an allowed override: `partial` |
| ui wait | in an app with UI tests (a tracked Swift file whose code names `XCUIApplication`), each tracked `UIWait.swift` holds the bytes of `UIWait.swift.tmpl` of skill `ios-apps`, and there is at least one. Else it prints `warning`, which is no miss and changes no verdict. An app with no UI tests has no line |
| github route | one job of one workflow runs slow tests or pictures on a GitHub Mac (decision `iphone-runs-in-two-places`). It starts by hand (`workflow_dispatch`) or by the added label `iphone-ci`, runs on a `macos-*` or `xcode-*` image, uses `actions/sim-boot`, and in the same job runs `make native-check`, `make ui-test`, `make screen-check`, `sim-test` or `screen-check`. A target of the root Makefile counts too when its recipe or a prerequisite's runs one of these, or hands `sim-test` or `screen-check` to a tracked script that runs that argument, as `$N` itself or through a variable that a plain assignment (`name=$N`) gave it. A tool only printed, looked up (`command -v`) or asked for help does not count. Each job it needs must run on the same start. Else it prints `warning`, which is no miss and changes no verdict |

The hand row `ios-by-hand` reads the lowest iOS, the tokens, the test style and the test shapes.

## Test pick

`$PY $P/lint/compliance_probes.py test-pick .` runs `$P/skills/ci-hygiene/pick_check.py`, the one home of the
check, and grades its report. Unlike the other probes, it runs the child's own `select` command. The full lines
come from `$PY $P/skills/ci-hygiene/pick_check.py --root .`, and step 22 of `ci-hygiene` says how to fix each.
A strict run adds `--every-code-file`, which judges each code file and not only the files of recent changes.

| Score | When |
| --- | --- |
| out | a `missing-test`, `no-rule` or `pick-miss` line |
| partial | a `shared` line, or `skip-any: 0 of N` |
| in shape | none of those. `checked-by`, `gone`, `every-test` and `also` lines give no miss. `also` lines come only under `strict`, and judge the `test-pick: shared` exception row (decision `strict-run`) |
| unknown | a `stale-case` line, or the check cannot grade the repo: no profile, a stale or shallow checkout, a failed `select`, a hang, an unknown line kind. Do not fetch to fix it |

## Records page

A gap in the records page row is one change in the repo, in one pull request:

1. `git rm docs/records.md`, and add the line `docs/records.md` to `.gitignore`. The commit's last paragraph carries `Drops-lines: docs/records.md -- a generated page, now written to the branch pages`.
2. Add `.github/workflows/pages.yml`, with the default branch in place of `main`:

```yaml
name: pages
on:
  push:
    branches: [main]
permissions: {}
jobs:
  write:
    concurrency:
      group: pages
      cancel-in-progress: false
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8 # v5.0.0
        with:
          ref: main
          persist-credentials: false
      - uses: swlshiv/claude-settings/actions/pages@stable
```

3. Where `.github/stamp.json` exists, add `"pages"` to `merge.keepBranches` (inside the `merge` block), and `{"name": "pages", "reason": "..."}` to `merge.ignoreChecks`.
4. Where the repo's `zizmor.yml` lists each claude-settings action for `ref-pin`, add `swlshiv/claude-settings/actions/pages: ref-pin`.
5. After the merge, the `pages` run is green and `git show origin/pages:docs/records.md` prints the page.

## Excel

`$PY $P/lint/compliance_probes.py excel .` grades each item on its own line. A child with no tracked workbook
or VBA file (`.xlsx .xlsm .xlsb .xlam .xltx .xltm .xls .xla .xlt .bas .frm .cls`) is `n/a`. Comments do not count. Exit 0:
in shape or n/a. A child whose tracked extras file names a kind other than excel is `n/a` too, when it tracks no VBA export and no workbook that can hold macros (`.xls .xlt .xlsm .xlsb .xlam .xltm .xla`). An unreadable `.bas`, `.frm` or `.cls` keeps it in scope. Exit 1: a gap. Exit 2: unknown, with no gap.

| Item | Pass when |
| --- | --- |
| kind | `.claude/layout-extras.json` names `"kind": "excel"`. No file or another kind is a gap; a file that cannot be read is unknown |
| hidden-starts | a workflow uses the shared `actions/hidden-starts` of the claude-settings repo. An action not yet in the parent's `actions/` folder is unknown, never pass |
| excel-checks | a workflow uses the shared `actions/excel-checks`. Graded as hidden-starts is |

## Words

`$PY $P/lint/compliance_probes.py words .` lists each retired word in the child's change. A retired word is a
"Not" name in a row of `GLOSSARY.md`. The probe reads what the child adds against the merge base with its
`origin/main`. It reads the paths and the lines that its commits, work tree and untracked files add, as the check
reads them. With a merge base, reported paths are relative to the repo top: a root in a subfolder reads the whole
repo's change. With no `origin/main` or no merge base it reads the root's tracked files, with paths relative to the
root. It never edits or pushes to the child.

The probe holds no word list. On each run it reads `GLOSSARY.md` and `lint/check_glossary.py` from the
parent clone. It calls the check's own readers: the path read, and the read of identifiers, rule
anchors, record slugs and hook messages. A word the glossary brings back is gone from the next run. A
`word (this sense)` name is read in paths, anchors and slugs only, never in a code name. Prose is not read.

The retired names (the `## Retired names` table) are also read over the whole tree, in code files and rule files
(`CLAUDE.md`, `.claude/rules/`), comments included, never under `docs/` or `records/`. A code file that nobody writes by hand is not read: a lock file, a `.min.` file, a tool's copy (`skills/`, `plugins/` or `worktrees/` under `.claude/`, `.agents/`, `.codex/`, `.cursor/` or `.gemini/`, `.github/skills/`, and `.yarn/`, `.venv/`, `.build/`), `node_modules/`, `vendor/`, `third_party/`, `dist/`, and a file that says it is generated. A rule file is always read. That read runs with no base,
and always under `strict`, which counts each hit as one miss. A run with a base outside `strict` reads added lines
only. These are none: a name in double quotes on a line that cites the owner, a line marked `glossary-ok`, an
`(inside words)` name that starts inside a word, and a name that runs on with a hyphen. The item reads `  <old name>: <file>:<line> retired name; use <new>`.
A term of the child's own `GLOSSARY.md`, at its root, spans a retired word, as a claude-settings term does.
Terms come only from a four-column `## Terms` table there. Another shape gives no terms.
A child term that repeats a claude-settings term, or is the retired word, does not.

A whole-tree read can take a minute on a large repo. The check reads hook
messages in `hooks/` only. That fits the layout of claude-settings, and a child with another layout has
no message read.

Each hit is one item line, `  <word>: <file>:<line> <detail>`, on one line even when a message holds a
newline. A path hit has `-` for the line. One more line, `glossary read at <sha> of claude-settings`,
names the parent commit whose glossary the run read. It adds `(uncommitted)` when `GLOSSARY.md` differs
from that commit. Name the commit in the report, so a later run on a moved list is read against it.

A committed file that does not decode as UTF-8 text, or an untracked binary, is still read by its path. One note
line, `unread: <N> files, <the first three>`, names those files. They do not make the group `unknown`. An untracked
file that is not UTF-8 text and not binary makes the group `unknown`, as the check does.

| Exit | Group line |
| --- | --- |
| 0 | `words: in shape` |
| 1 | `words: out`, one item line per hit |
| 2 | `words: unknown`: `GLOSSARY.md` cannot be read, it has no rows, a Python file does not parse, no tracked file could be read (whole-tree read), the check cannot read the diff, an untracked file that is not UTF-8 text and not binary, or the run passed `WORDS_DEADLINE` (`stopped at <file>, N of M read`) |

A copy of the probe with no `GLOSSARY.md` beside it, such as an installed copy under `~/.claude/lint`,
is `unknown`, never `in shape`.

## Supersede

`$PY $P/lint/compliance_probes.py supersede .` finds child text that departs from a shared rule and names
no known exemption. A claude-settings rule wins over such text. The fix goes in the child: rewrite the
text, or name the exemption.
The probe reads the files that Restates reads (below): the child's tracked `CLAUDE.md` files (any folder), the root
`AGENTS.md`, `.claude/**/*.md`, `docs/rules/**/*.md`, the shared rule files, the ci-hygiene skill files and the
layout's rules folder, a paragraph or list item at a time. Wrapped lines are joined. A list
item, a table row or a heading starts a new unit, and a heading or table row is one unit alone. A fenced
code block is never read. A file reached twice, by a symlink, is read once. It reads Markdown only, and never
edits or pushes to the child.

The probe holds no rule list. On each run it reads the live anchors through `rule_audit.claude_md_anchors`
in the parent clone. A root that holds all the rule files, with at least 90% (`lint/compliance_probes.py: NA_SHARE = 0.9`) of the live anchors in them, is
a claude-settings checkout: `n/a`.

It also lists a dead cite: a `rule:<id>` in any tracked Markdown of the child, outside a code fence, that is no
live anchor and no anchor of the child. The line names the file, the line, and the new id when the retired names
table of `GLOSSARY.md` has one.

Departure wording, in one sentence, in any case:

- a cue (override, overrides, overridden, overriding, overrode, "instead of", "unlike", "do not apply", "does not apply", and the
  contracted forms) beside a shared rule: global, shared or parent, then a rule noun (rule, ruling, instruction,
  `CLAUDE.md`) within three words; or `claude-settings` alone.
- "never", "not", "isn't" or "aren't" "inherited" beside a rule word: rule, ruling, designation, tier,
  `claude-settings`, `CLAUDE.md`.

Technical prose has none of these: "overrides the parent method", "instead of the global tsc", "Env vars are
not inherited by the worker". Two forms are no cue: "instead of" before copying, restating, repeating or pasting, and
"override" in backticks or after "owner's". A paragraph or list item that only quotes or agrees with a rule is not a hit.
A conflict with no departure wording, or a departure split over two sentences, is read by hand, and so is hook
and code text. Strict does not ask for that reading.

| Item line | Means |
| --- | --- |
| `  departs, no exemption: <file>:<line>: <text>` | departure wording, and no valid exemption in the paragraph or list item. `<line>` is its first line |
| `  unknown exemption rule:<id>: <file>:<line>: <text>` | the paragraph or list item says "known exemption" or "known exemptions", and the id is no live anchor. With no id (`?`) it counts only beside departure wording: a child's own lint exemption is not ours. A departure with such an exemption gets this item alone |
| `  redefines rule:<id>: <file>:<line>` | the child holds a `<!-- rule:<id> -->` anchor that is a live claude-settings anchor |
| `  known exemption, passes: <file>:<line>: <text>` | a departure whose paragraph or list item says "known exemption" and names a live `rule:<id>`. Not a hit |

A bare `rule:<id>` with no "known exemption" never passes a departure. Text is cut to 160 characters. N in
`supersede: out - N line(s) to read in M file(s)` counts the flagged items, never the pass lines.

| Exit | Group line |
| --- | --- |
| 0 | `supersede: in shape - M file(s) read`, or `supersede: n/a - this is claude-settings` |
| 1 | `supersede: out - N line(s) to read in M file(s)`, one item line per hit |
| 2 | `supersede: unknown`: the rule text cannot be read, it has no anchor, a tracked file of the child cannot be read, or a code fence is still open at the end of a file (the file and the fence's line are named) |

## Restates

`$PY $P/lint/compliance_probes.py restates .` finds a child unit that copies the text of a claude-settings
record. A child names the record and keeps only what applies to its repo (decision child-cites-not-copies).
The fix goes in the child: replace the copy with the record's name.
It reads the units of Supersede's files, plus `docs/rules/**/*.md`, the shared rule files, the ci-hygiene skill files (`CI_SKILL_FILES`) and the layout's rules folder. It reads the records from the decisions folder of the
parent clone, never the child's own. It holds no copy of them. Before it compares, it drops headings, `Kind:`,
`Plan:` and `Home:` lines, HTML comments, code spans, numbers and time zones, on both sides. Quoted text is read.

A unit is a hit when runs of 5 or more words that it shares with records cover at least 12 of its words
and at least half of them. A line with under 12 shared words passes, a citation included.

An item names the file, the line and the record. It never prints record text.

| Exit | Group line |
| --- | --- |
| 0 | `restates: in shape - M file(s) read`, or `restates: n/a - this is claude-settings` |
| 1 | `restates: out - N line(s) to read in M file(s)`, one item line per hit |
| 2 | `restates: unknown`: the records folder cannot be read or holds no record, a rule file of the child or its layout cannot be read, or a code fence is still open at the end of a file |

Child CI runs the same probe through the action `actions/claude-md-cites`, after `actions/checkout`.

## Aligned

`$PY $P/lint/compliance_probes.py aligned .` runs in a pull request, with `BASE_SHA` set (the action sets it to the base branch).
Outside one, on a branch: `BASE_SHA=origin/main $PY $P/lint/compliance_probes.py aligned .`. At `main`'s tip it proves nothing.
`HEAD_SHA` defaults to `HEAD`. `PR_BODY` defaults to the body in the event file that `GITHUB_EVENT_PATH` names. It finds a record and a rule unit that cites it moving apart. Either the record changes and no citing unit
does, or a citing unit changes and its record does not. A unit cites a record by its slug alone in a
code span, or by the `<!-- rule:X -->` anchor the record's `Home:` line names. A PR body line
`Rules checked: <record> — no change` clears one record (decision child-cites-not-copies). It reads one
`git diff` and writes nothing. The fix goes in the PR: change the unit, or add the line to the PR body and push a commit.

| Exit | Group line |
| --- | --- |
| 0 | `aligned: in shape - ...` |
| 1 | `aligned: out - N line(s) to read in M file(s)`, one item line per hit: record, file and line |
| 2 | `aligned: unknown`: `BASE_SHA` is missing, the diff cannot be read, a record or rule file cannot be read, or a gap is found and no PR body can be read |

Child CI runs it as the second step of `actions/claude-md-cites`, on `pull_request` runs only.

## Hooks

`$PY $P/lint/compliance_probes.py hooks $P` compares the `.hooks` of the parent clone's `settings.json` with the `.hooks`
of the live file. The live file is the one `install.sh` writes: `$CLAUDE_CONFIG_DIR/settings.json` when that
variable is set and not empty, else `~/.claude/settings.json`. `SessionStart` is dropped on
both sides, since a cloud install rewrites it. Both sides print as key-sorted JSON, so key order is no
difference. A difference prints as a unified diff, each line indented two spaces: `clone` is `-`, `live` is `+`.
For in shape and out, the first line after the verdict is `  trusts: clone (<root>/settings.json); live (<live>) is the copy checked`, where `<live>` is `~/.claude/settings.json` or `<dir>/settings.json`, the file read. The clone is the trusted side, since `install.sh` writes the live file from it. A clone with no `settings.json` is n/a. The probe is `unknown` when the live file is missing, or when either file cannot be read, is not UTF-8 or is not JSON. It is also `unknown` when either file is not a JSON object, or its `hooks` is not an object. A file with no `hooks` key compares as empty hooks. `in shape` compares the entries. It does not look for the script of each entry.

## Hook runner

`"$CLAUDE_PROJECT_DIR"` stays the folder where the session started. In a worktree, a hook anchored by it alone runs that
tree's script, and reads that tree. `run-hook.sh`, beside this file, runs the script of the checkout that the current
folder is in, only when that checkout is the launch repo or one of its worktrees. In every other case it runs its own
copy. A child keeps it as `scripts/run-hook.sh`, executable, and names each hook
in `.claude/settings.json` as `"$CLAUDE_PROJECT_DIR"/scripts/run-hook.sh <script> [args]`.

## Facts

`$PY $P/lint/compliance_probes.py facts .` reads each `Facts:` line of the child's records and asks GitHub whether it is
still true (decision `facts-line-checks-state`). It needs `GITHUB_TOKEN` or `GH_TOKEN`, and an origin on GitHub: without
them it is `unknown`. A false fact is a gap. The fix is the record: state what is true now.

## CI

`$PY $P/lint/compliance_probes.py ci .` grades the jobs that `all-jobs-passed` needs, by skill `ci-hygiene`. The
`pull_request` types hold `opened`, `synchronize`, `reopened` and `ready_for_review`. A job that tests or builds on a
draft, or runs a script on macOS there, is a gap. Off a Mac, a step whose name `merge.readyChecks` lists for its job is
meant to run on a draft, and is no gap. That holds only where the merge tool reads it: a workflow named `checks`, a job
with no matrix, and not a row it never reads from a draft. A job is light when each step it runs on a draft is a bookkeeping
action, the `queue-scope` action at `@stable`, or a detect step: its script makes an output that gates other work, and
each command in it is `git`, `echo`, `printf`, `test`, `[`, `grep`, `sed`, `awk`, `jq`, `cut`, `cat`, `set`, `true`,
`read`, or `bash` or `python3` running a script under
`.github/scripts/` (not read), beside shell control words. Any other command, an unreadable script, or a `uses:` step
whose action is not in the bookkeeping list is not excused. Off a Mac, a shared lint or a setup action is light
too (`CI_DRAFT_LIGHT_USES`), and so is a `run:` step when each command it resolves to, through the tracked
`Makefile` and `package.json`, is a linter or a shell word (`CI_LIGHT_LINTERS`, `CI_LIGHT_SHELL`). A command
resolved to a test or a build is a gap. A package install (`npm ci`, `npm install`, `pip install`, `apt-get install`) is
light there too. Off a Mac, a step that is not shown to be a test or a build is light in a job that `merge.lintJobs` of
`.github/stamp.json` lists. A list without `checks` is unknown. Any other action or `run:` step on a draft is unknown: read it for the hand row
`ci-heavy-on-draft`. Off a Mac, a committed `pass` of that row that quotes each line of a step's script, blank and
comment lines aside, joined by `" and "`, clears the `run:` step (decision `strict-run`). Also unknown is an `if:` whose answer depends on the value of an output that is not known. An output is known
in two cases. A skipped step or job leaves it empty. The `queue-scope` action at `@stable` gets its values from the
action's own script, on a draft with and without a merge queue. An output of a child's own script stays unknown, but
for one on `merge_group`: an earlier step with an `id` and an `env:` value that is a test, whose script writes
`echo "name=${VAR}" >> "$GITHUB_OUTPUT"` once, with only plain commands before it. Each later line writes a fixed text
under another name, or only tests and prints. The probe judges that test.

`rollup` reads the workflow with the rollup by the child rules of `lint/all_jobs_passed_rules.py`: each job that runs on a
ready pull request is in `needs:`, and the shared action at `@stable` judges them. The action's step also sets `workflow:`, so
the child's own CI checks this on each change. A rollup written by hand is a gap. An `if:` or a `with:` that the rules do not
read is unknown.

`shared-checks` asks for the shared actions at `@stable`: `ste-lint` and `claude-md-cites` of a repo with Markdown,
`zizmor` of a repo with a workflow, `code-check` of a repo with code the action reads. A missing one is a gap.
A call counts only when it runs whole on every pull request (decision `strict-run`). Its job, or the job that calls
its local workflow, is in the `needs:` of `all-jobs-passed`. A pull request starts that workflow. The job and step
run on a ready pull request and on `merge_group`. No `continue-on-error` hides a red step. No input narrows the
check: `actions/shared-check-inputs.json` lists each input and how it is judged. `code-check` needs a `base`.
What cannot be read is unknown. A child whose CI waits for compliance is judged on `needs:`, inputs and
`continue-on-error` alone, since the `pull-request` item gives the wait. Each line names the job, the step and the
edit. Limits: note `shared-check-file-excludes`.

`edited-tests` reads every tracked workflow. One job must run the pull request's edited test files on a draft push, with
`actions/touched-tests` (skill `ci-hygiene` snippets, "Child's edited-tests job"). Its `profile:` is the child's replay
profile: another or none is a gap, and an expression is unknown. A local reusable workflow that holds the job is not
followed: unknown. A child with no replay profile is unknown. A child with no file that its profile's `tests` pattern
matches is n/a.

`hang-stop` reads every tracked workflow (decision `hang-stop`). No job or step sets `timeout-minutes`, each `run:`
step runs under the hang-shell line of skill `ci-hygiene` snippets, "Hang stop in a child repo", and its job has a
claude-settings `uses:` at `@stable`. A local action that a job uses is read too. A job with `actions/checkout` also has
git's silence stop ("Hang stop in a child repo"); a checkout inside a local action is not read. A remote reusable
workflow, a remote action and a local action that no job uses are not read. No command caps its total time either: no
`timeout` or `gtimeout`, in a step or in a shell script the step names, and no Playwright `globalTimeout`.

For the merge queue, each needed job runs on `merge_group` unless the rollup's `scope-skips` names it. In a needed job
that runs or may run there, a step whose `if:` is false or unreadable there is unknown, unless it is light: a
bookkeeping or `queue-scope@stable` action, or a script of light commands with no `.github/scripts/` call. A step only
for after `failure()` or `cancelled()` is excused, and a setup, artifact or cache action is light here
(`CI_PROVES_NOTHING`). So are a step that no queue run starts, a step
that one leg of a literal matrix runs, and a step narrowed by a scope output that an empty or `true` answer runs, where
the job that computes it expands a base that is set on `merge_group` (the pass line says its script is not read). A diff base
that is empty there passes when the step's own script reads it only behind a guard: `if [ -n "$BASE" ]`, a test that
the event is another one, or an `&&` list after either. The variable is one of the step's `env:` or
`GITHUB_BASE_REF`. Each command is light, not a script, each `git` command only reads and prints (`git -C dir` and
`git --no-pager` are read; any other option before the subcommand is not), and the script writes no file and uses no `read`, `::set-` command or `${N:=}`.
No queue run starts a step whose `&&` chain, with no `||` and no grouping, holds `github.event_name == 'push'`, or, in a
workflow with no `workflow_call`, `github.event_name == 'workflow_dispatch'` or `inputs.<name>`. Its outputs are empty
there: it is excused when only `if:` and `strategy:` read them, or an `env:` value that the probe judges:
one of a step that no queue run starts, or of a gate whose script only writes it as above, tests it and prints. Any
other `env:` read is unknown. A job `outputs:` map hands a read on, so its readers are followed over any number of jobs.
`scope-flag` asks that no scope output turns a needed check off on a push, a daily run, a hand-started run or a failed
scope job; the edit is `(<output> == 'true' || github.event_name != 'pull_request')`.
The line for a job names its first such step, its `if:` and, where one is known, the edit that clears it.
The module docstring holds the rest.

| Exit | Group line |
| --- | --- |
| 0 | `ci: in shape`, or `ci: n/a - no tracked workflow` |
| 1 | `ci: out`, one item line per gap |
| 2 | `ci: unknown`: a workflow, an `if:`, a diff base or a job's weight cannot be read, or no workflow has the rollup |

## Tool versions

`$PY $P/lint/compliance_probes.py tool-versions .`, part of the strict run (decision `tool-pins`). Homes are the root
`.tool-versions`, `.python-version`, `.nvmrc` and `.node-version`. A `package.json` `engines.node` range must allow the node home. It
reads each `<tool>-version` and `<tool>-version-file` input in workflows and action files, and the `default:` of a
`<tool>-version` input there.

| Exit | Group line |
| --- | --- |
| 0 | `tool-versions: in shape`, or `tool-versions: n/a - no version file and no setup step` |
| 1 | `tool-versions: out`: two homes disagree, a value differs from the home or has no home, or python is older than claude-settings' pin with no reason, or a YAML value such as an unquoted `3.10` (read as 3.1) |
| 2 | `tool-versions: unknown`: a file that is not UTF-8, or a version the probe does not read |

A comment `pinned: <reason>` on the line or above it clears a difference and an old python, never a missing home.
On a matrix value, the reason may also sit at the matrix key. Not read: a setup step with no version, the runner's own
python3, a version file below the root that no step reads, a Dockerfile, a Makefile and `requires-python`.

## Copies

The copy probe and its verdicts are in `copies.md`, beside this file.
