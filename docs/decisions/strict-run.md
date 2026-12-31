---
id: pending
slug: strict-run
---

# What a strict run checks, and what it may excuse

## The owner's rulings

Not copied here. Decision `private-repos-no-ci`, section "Owner rulings on hosted CI", holds them: the 2026-12-22 23:34 CST ruling on "brought to compliance" and the 2026-12-23 00:43 CST ruling on a strict run.

The rulings below are held here. One is in reported words (card 1371, `own-skills-ensure-tests-mapped`, saved on the waiting page 17:47 CST Dec 24, 2026 as a comment, with no option picked): "the CI skill or the compliance check ensures that each repo's tests are split and mapped, so draft and ready runs are effective and quick." The `test-pick` probe grades it: mapped by its `no-rule` and `missing-test` lines, split by its `shared` lines and audit item 18's longest job. `shared` does not count the suites of a `pick_only` part. Under strict it reads every code file, not only recent changes.

Owner, 2026-12-24 19:11 CST, typed in the CI speed lane's chat. The question: degen has four server files that each pick more than half of its tests. May it have an exception row, or does it split the shared test class first? On the split: "this shudda been the obvious answer". So a wide `shared` line is fixed by a split, and no exception row is asked for while a split is possible.

Owner, 14:53 CST Dec 26, 2026, typed to the Mac session and relayed by mail a6a0b8400b7f, on the two gaps behind a screen check that waited a fixed six seconds (the finder of fixed waits skipped check tools, and a strict run never looked for a fixed wait in a child): "fix the other two gaps as mentioned here as well, that's a large fault in how compliance check was consturcted". The probe `fixed-wait` closes the second gap.

Owner, 14:57 CST Dec 26, 2026, typed to the Mac session and relayed by mail d1bb3f0769e6, on "I'll send you the full list, along with a change that stops a new rule from slipping through this way": "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". The words answer a list of holes through which a child repo reads in shape while a check is off. So the item `ci: shared-checks` counts a call of a shared check only when it runs whole on every pull request: a job that `all-jobs-passed` needs, started by a pull request and the merge queue, red when the check is red, with no input that narrows it. A private repo whose CI waits for compliance is judged on `needs:`, inputs and `continue-on-error` alone. So the item `ci: rollup` runs `child_problems` on the workflow that holds `all-jobs-passed`, and asks for the action's `workflow:` input, so the child's own CI checks its wiring on each change. A rollup written by hand is a gap.

Owner, 13:56 CST Dec 27, 2026: "New compliance checks start as warnings; bring me the trial numbers before one refuses a merge." So `fixed-wait` is a warning group (`WARNING_GROUPS` in `lint/compliance_probes.py`): `strict` prints its findings as `warning:` lines and `parent` as one CI warning, and neither counts them. It also lists a `ui-wait`, a UI wait with its own bound, which the finder's `--check` does not fail on. Once he has the numbers and says yes, the group leaves that constant and counts. It adds 13 to 17 s to a strict run on degen (load 6 to 9) and 34 s here (2026-12-27, one run each).

`start-hooks` (a repo's own `SessionStart` setup that no record names) is a warning group for the same words.

A new hand row starts with `warn` in its marker until he has its trial numbers and says yes: `strict` prints its gap or unread reading as a `warning:` line and counts neither. That those words of 13:56 CST Dec 27, 2026 cover hand rows is the session's reading of them, not his words; a refuter checked it on Dec 28, 2026. `presses-never-wait`, `save-tests`, `route-trips` and `screen-requests` landed after his words, so they hold `warn`.

Each warning check of the compliance check has a verdict that is a roadmap step waiting on the owner or a trial. This tie reads only those checks, not `STALE005` or the reply judge. `WARNING_STEPS` in `lint/compliance_probes.py` names the step, or holds the recorded verdict, and `test_compliance_probes.py WarningSteps` fails a warning check with no entry. A status build of the two page writers prints `step <id> waits on the owner or a trial, and no open item names it`. Cost: the line is read in the build that already runs when the step files change; the writer passes it a scratch copy of the items; no process is added and no file is kept. So it shows at a write that rebuilds the status file, not at every write.

## Status

Lane 1, the command, lane 2, the exception list, lane 3, the hand readings, lane 4, the CI probe unknowns, and lane 5, the UI row, are built. A strict run can print pass.

Limits of the command:

- A hang in a probe other than `words` and `test-pick` stalls the command.
- A hung git inside `words` also stalls it: `git` in `lint/check_glossary.py` takes no hang stop.
- A child's `known exemption` text counts as a miss only where the supersede probe prints it.
- claude-settings' own jobs still read unknown in the `ci` probe: their scope comes from its own script. The probe reads the shared `queue-scope` action, and, on `merge_group`, a test in an `env:` value that a step's script writes as an output.

## Picks

Session picks, 2026-12-23 04:23 CST, after a refuter read the plan at 04:22 CST. Not owner rulings. Each may change on his ruling.

- A row a session can read and the tool cannot grade blocks. The owner's words cover only rows the check can never grade.
- An exception row needs his dated grant, quoted in the row. Decision `compliance-defined` already needs this for a repo's own exemption.
- A private repo with CI off fails a strict run until its CI-on commit is judged.
- The command and the list design below are picks too.

## The command (lane 1)

`python3 lint/compliance_probes.py strict <child>`

- Runs every probe in `GROUPS` except `scorecard`, plus `lint/find_copies.py`, and `lint/check_agent_models.py` on
  each tracked `.claude/agents/*.md` of the child. `hooks` runs on the parent.
- Counts each `lag` item as its own miss, so the verdict holds what the start line lists. An exception row names one as `lag: <name>`. Session pick, Dec 24, 2026, after a refuter ("holds with changes"). Not an owner ruling.
- Leaves `no test on merge` out, in one line, while a private repo has `requiredChecks` "none" and no workflow has a `pull_request` trigger: `ci` already gives that wait as a known gap.
- Counts a rolled-out mark or extras file that `layout` misses once, under `layout`.
- Prints each `pinned on purpose` line. It is a miss unless its comment cites a grant in the form an exception row needs: a date, a time and quoted words. No exception row reaches it.
- Sets its base from the child's origin/main. An uncommitted child tree is unknown.
- `facts` reads the repo of the child's origin, never one the caller names. An origin off GitHub is unknown.
- A checkout that lacks commits of origin/main, behind or diverged, is unknown and names how many. One that is only ahead is judged as it is.
- A missed group score with ungraded lines shows them under its group line. They add nothing to the miss count: the graded misses count, or the group once when it has none.
- An `unread: N files` note of `words` is unknown.
- Judges printed scores and item grades, never exit codes.
- Passes: `in shape`, `pass`, `n/a`, `parent-covered`. Misses: `not rolled out`, `partial`, `out`, `gap`, `known gap`. Unknown: `unknown`, a crash, a probe's own hang stop, or no verdict.
- `ci: n/a` for a repo with no workflow is a miss.
- A child's own exemption is a miss: `known exemption` text, or `tools/ios-ci-exemption.json`. No row of the exception list reaches it.
- Prints one line per miss, unknown and exception used. Last line: `strict: <pass|fail|unknown> - <counts or reason>; child <sha>, parent <sha>`. Exit 0 pass, 1 fail, 2 unknown.
- Prints `pass` when no row is a miss and no row is unknown.
- Reads no stdin. Writes no file.

## Hand readings (lane 3)

Session picks, 2026-12-23 12:00 CST. Not owner rulings.

- Each row of skill `compliance-check`'s probe table and each audit item of `ci-hygiene` carries one marker: `hand`, `probe` or `none`. A row a probe reads only in part is a `hand` row.
- The readings are the `hand` group of the child's scorecard. The skill holds their form and what strict checks.
- The row `hand:silent-undo` asks for no unjudged hit, not for no hit: nothing can remove a hit of an old merge. Session pick, 2026-12-24 01:29 CST, after a refuter's read.
- A reading is stale, and unknown, when a file that its row reads changed since the child commit it names. The row's marker lists those files as git pathspecs under `reads:`. A file that the reading cites counts too. A row with no list is stale after any change. The scorecard never counts. A list too narrow passes a broken row, so a row gets one only when no file outside it can break its answer.
- A reading is also stale when the row's question changed since the parent commit it names. A new text is a question change unless each commit on the parent's first-parent line that changed the text raised the marker's `w` number. An unrelated parent commit keeps it fresh.
- The group line may name a further pair of commits for the rows read later, so no reading claims a head it was not read at.

The `ci` probe reads one hand reading itself. A committed, fresh `pass` reading of `hand:ci-heavy-on-draft` clears a `run:` step of `draft-skip` that the probe could not weigh. The finding holds one or more quotes joined by `" and "`. A step is cleared only when the quotes hold each line of its script, blank and comment lines aside; a leading `run:` may stand in a quote. A job's unknown line goes when each such step is cleared. A step read as heavy and a macOS job stay a gap. A job whose `runs-on:` is not shown to be off macOS is cleared by no reading and by no list. A job that `merge.lintJobs` of `.github/stamp.json` lists needs no reading. Cost: the reading is read at most once per workflow, and only when a step is not weighed.

On a `runs` source, `hand:ci-longest-job` also reads each cited run's jobs, one page of 100 per run. The quote names the job that ends last in each cited run, the `all-jobs-passed` rollup aside. It may name any number of jobs. A run that ends on an unnamed job is unknown. For each run, strict prints that job's seconds and its lead over the next job. A job list past one page is unknown. Session pick, 2026-12-24, by a refuter's smaller route; ruling `own-skills-ensure-tests-mapped`. Cost: at most one jobs read per cited run, on a strict run only, and no file written.

The tool cannot check:

- that a quote answers its row's question;
- that a `ran` command was run, or printed the quote;
- that a commit or a run shows what the reading says;
- that an `n/a` reason is true.

The reviewer of the child's pull request reads these.

## This repo, judged as a child

claude-settings' own tree is judged by the same groups: the checks.yml job `checks` runs `compliance_probes.py parent .` on every run of the job. The groups it does not take, each with its reason, are `PARENT_SKIPS` in `lint/compliance_probes.py`, the single items are `PARENT_ITEM_SKIPS`, and a lane that adds a group (`fixed-wait`, `secrets`, `scripts`, `markers`, `map`) leaves that step green.

## Every code file (test-pick)

Session picks, 2026-12-26, after a refuter read the plan. Not owner rulings. Each may change on his ruling.

- A strict run adds `pick_check.py --every-code-file`. It asks code files, not every path that is not Markdown: whole trees give mostly false `no-rule` lines on icons, images and data files.
- Code is a language of `lint/code_check_standard.json`, `sql`, `jinja` and `vba` (Excel macros) aside, or what a replay profile's `code` matches. The design folder and the profile's tests are left out.
- No time cap (decision `hang-stop`). The pickers of ios-adblock, home, mailaudit, degen and q_max take many paths in one run. banchi's takes one path per process, so banchi is the longest run. q_max's row needs a picker that knows `--each` (compassdc/q_max pull request 45); an older q_max reads it as a path.
- Measured 2026-12-27 with `pick_check.py` on a fresh clone of each child (q_max at the head of that pull request), one at a time, on a 4-core machine at load 14 to 17, wall time.

| Child | Files asked | Time |
| --- | --- | --- |
| ios-adblock | 85 | 6 s |
| home | 113 | 6 s |
| mailaudit | 140 | 5 s |
| banchi | 505 | 98 s |
| degen | 579 | 22 s |
| q_max | 778 | 21 s |

## The exception list (lane 2)

Owner, 2026-12-24 19:32 CST, typed to the Mac compliance session 7268413f, relayed by mail bce6f10dcfad and dea1edf22dd8: "as long as we've been able to split the test as much as we can / particleize it as much as we can and map tests as best as we can ie after two refuters have looked at how the server's setup and th etests that run and at the frequency they run and those all are of consensus that this needs to occur then ok ill allow a named execption".

His words set four conditions for a named exception:

- The tests are split as far as it goes.
- The tests are mapped.
- Two refuters have looked at the server's setup, the tests that run and how often they run.
- Both agree that the exception is needed.

A session's reading of his words, not his words: the exception is for degen's `server/api.py` and `server/db.py` by name, after the split, the map and two new refuters who agree; no other file and no other repo. Two refuters read degen after its split and its map, and both hold that these two files need the exception (degen's record `shared-server-files`, at degen commit c0f58818f, section "Exceptions, files still over half"). So the row stands. `server/media.py` is not in the row: it waits for the owner's grant (waiting-page card 1395).

The reader is built. The list is `lint/compliance_exceptions.json`, a JSON list in claude-settings only. `strict` never reads a child's copy. A missing file reads as an empty list.

| Field | Holds |
| --- | --- |
| `row` | the exact group and item, such as `ci: queue-ready` or `hand: waiter-loops` |
| `grade` | the one miss grade it excuses; `partial` for `test-pick: shared` |
| `repo` | a name in `docs/children.txt` |
| `reason` | why (the file is public, so no private detail) |
| `grant` | his words in double quotes, with the date and time |
| `paths` | for `test-pick: shared` only: the exact files it excuses |

- A row covers its `group: item` in every file of the repo. Only a `test-pick: shared` row names files.
- An excused line prints as `excepted: <line> (grant <date>)` and is no miss. It also names a listed path that the `shared` line does not print.
- A `shared` line that names another file, or that was cut to `showing 3 of N`, stays a miss. So does a `test-pick` that skips for no change.
- Strict fails on: a row name it does not know; a grade that is no miss grade; a repo not in `docs/children.txt`; a grant with no date, time or quoted words; a missing `paths`, or `paths` on any other row; a `test-pick: shared` row not graded `partial`; a file that is not valid JSON; and a stale row of this child, with the remedy "delete the row". A row is stale when its item passes; the next bullet judges a `test-pick: shared` row instead. An item the run could not read is neither excused nor stale, and no row of a group not read whole is stale.
- A `test-pick: shared` row is judged by its own files, since a `shared` line is cut at three files and names no data file that no recent change holds. `strict` passes them to `pick_check.py --also`. The row is in use when one is wide. A narrow or gone file is a miss: take it out of the row. A file that no rule names a test for is a miss of the picker's map. The row is stale when no file is wide, has no rule or had a failed select. A wide file that the `shared` line does not print shows as `exceptions: in use`, unless that line was cut.
- A row name is known when its group is a probe group, or `hand` with a marked id. A wrong item name in a probe group shows only in its own repo, as a stale row.
- A child's own exemption, `known exemption` text or `tools/ios-ci-exemption.json`, stays a miss.

## Private repos and CI (lane 6)

- The CI probe reads tracked workflow files, not a repo's runs. So a repo with CI off cannot show a run.
- A repo's job times come from its past runs first, where it has them. Owner, 2026-12-23 13:55 CST, typed in chat on waiting-page item 1306: "there'll likely first be a plentiful log of past ci runs depending on the repo, and, i think plenty of parts of ci dont need an actual clock to be measured of its ci time". Session's reading: a repo with past runs need not turn CI on only to time a job. `ci-hygiene` audit item 19 says how. Measured 2026-12-23 13:56 CST over REST: each private repo has 400 or more past runs (compassdc/q_max has none; its runs are in the old repo, swlshiv/q_max), and the job times of joyous and degen still read.
- The CI-on commit is made locally. It holds the triggers, a `merge_group` trigger, and `requiredChecks` from `none` to `first-proof`. Strict runs on that commit. Then it is pushed.
- With a `pull_request` trigger present, the probe never reaches the "waits for compliance" known gap. No exception is needed.
- Unlock: the CI-on pull request cites the strict verdict line. A reviewer reruns strict on the same head. No merge-tool gate is planned: it would be a new guard and needs a grant. The words of 14:57 CST Dec 26, 2026 above name no gate, and those of 13:56 CST Dec 27, 2026 want trial numbers first. Decision `private-repos-no-ci` does not name this step yet.

## A strict run of ci-hygiene

The audit items in `skills/ci-hygiene/SKILL.md`, section "Audit a repo", each answer yes, or n/a where the item says so. The procedure steps are not graded, because step 1 needs finished runs.

- The `pick_check` row and the audit items do not both count ci-hygiene: audit item 17 is read by the `test-pick` probe.
- Audit item 3 is a hand row. The session that reads it asks GitHub; the strict command does not.

## Which shared rules a strict run reads: the table

The ruling of 14:57 CST Dec 26, 2026, under The owner's rulings, asks for this.

`lint/rule_mechanisms.json` holds a `child` answer for each lint (`lint/check_*.py` and `lint/find_*.py`), each shared action, each strict row with a known gap and each record that an open gap names: the strict rows that read it, the debts it leaves open, or `none` with a reason. `child_problems` in `lint/rule_audit.py` fails a missing entry for a lint or a shared action only: a new guard, strict row or record asks for no line yet. It fails an answer that does not resolve. It also fails a debt whose slug starts with `child-`, or that holds a `Holes:` line, when no entry names it and it has no line `- **Outside the table.** <reason>`. It cannot judge that a row reads its whole rule, or that a reason is true. A reviewer does.

It runs inside the rule audit, on the plain path and on `--base`, so twice in a pull request's run here (`.github/workflows/checks.yml`) and never in a child. Cost: no new process and no file written. Measured Dec 26, 2026: 0.5 s of CPU on a 4-CPU cloud container at a 1-minute load of 18.

## Red cases

Strict must fail on each of these. Follow decision `test-practices` P2, P3, P8 and P12. Each case gets a mutant after the build.

- `not rolled out`
- `known gap` with no row
- an unknown grade
- a crashed probe
- a missing hand-read row
- a list row with the wrong grade
- a stale repo row
- an unlisted `known exemption`
- an unlisted iOS form
- a waiting private repo
- a repo with no workflow

Green controls: one repo that passes on exactly one listed row, and the same waiting repo after its CI-on commit.

## Lanes, in order

Each lands alone.

1. The command. Prints fail or unknown only.
2. The exception list. A row is added only when one is granted.
3. Hand-read rows and the audit items are input. Strict can print pass from here.
4. CI probe unknowns.
5. One UI row: `ui copy` of the `design` probe. `ste_lint` reads each app screen file. An error is a `gap`, so a miss. The checker is the owner's ruling (decision `plain-prose-lint`, "One checker for screen text"); that an error is a miss is his ruling too (owner, waiting-page card 1364, 2026-12-24 17:47 CST, option A: "Yes"): an app repo passes the strict check only after the wording errors on its screens are fixed.
6. The first private repo: its CI-on commit is judged, then pushed. Whether private repos join the merge queue is open: debt `private-repo-queue-clash`.

## Open

- Who may add an `all` row. His 00:43 CST words do not say. Strict refuses `all` until he rules.
- Debt `private-no-ci-passes-compliance` closes only on his ruling of the third pick.

## Risks

- `aligned` and `words` read only what a change adds. At main's tip they prove little.
- Hand-read verdicts are the session's word. Strict requires a source, and counts them `read by hand`.
- "Full alignment" is wider than today's probes (decision `compliance-scope`). Strict proves only what it lists.

Kind: build
Plan: docs/decisions/strict-run.md#lanes-in-order (all)
Home: lint/compliance_probes.py
