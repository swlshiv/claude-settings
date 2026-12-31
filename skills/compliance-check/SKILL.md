---
name: compliance-check
description: Use when the user asks how well a repo follows the global rules, or says "compliance check", "audit this repo against CLAUDE.md", or "bring this repo into shape". Not for ordinary code edits. Reads the repo, scores it per rule group, folder shape and screen readiness, and gives a ranked plan of lanes.
---

Audit the current repo (the child) against the global rules (the parent). Read and report. You write one file in the
child, the scorecard of step 4. Commit it in a worktree of its own, on a new branch, and open a draft pull request. The
strict command names the one other commit, for a private repo. A long name is the other edit (below). Never fetch or
run a `--fix` there, and edit nothing else.

Long names (card 1493, 01:29 CST Dec 31): shorten each long name the `slugs` group lists, during the run. Give the file
a slug of 32 characters or fewer (`git mv`), and re-point every cite of the old slug. `git grep -n <old slug>` must then
print nothing. Commit it with the scorecard. A cite in another repo, or one you cannot edit, goes in the report.

Most of claude-settings reaches a child with no act there. `arrives.md`, beside this file, says what does, and what a
repo must hold for the rest. This check looks for the rest.

## 1. Find the parent

Read the first `@<dir>/CLAUDE.md` line of `${CLAUDE_CONFIG_DIR:-~/.claude}/CLAUDE.md`, as the
SessionStart hook in the parent's `settings.json` does. Expand a leading `~`. Call `<dir>` the
parent. If the line or `<dir>/.git` is missing, stop and report the audit as unknown.

## 2. Load the rules

- Rule ids: the `<!-- rule:<id> -->` anchors in the parent's `CLAUDE.md` and
  `output-styles/shiv-stylisms.md`. `RULE_FILES` in `lint/rule_audit.py` names
  both files. Read them with `grep`, never the whole file.
- Group: the id prefix, such as `outcomes`, `shared-trees` or `git`. `gh-write-cloud` scores under `git`, and
  `questions-go-to-owner` under `output`. The style file adds `style`.
- Mechanism: `<parent>/lint/rule_mechanisms.json`, key `rules.<id>.mechanism.kind`.

A mechanism in the parent covers the child only when it acts there. Mark a rule `parent-covered`, and do not probe it,
when both hold:

1. The mechanism reaches the child. It is a guard rule, a hook that `settings.json` runs, or `merge/merge.py`. Or it is
   a check that the child's own CI runs through a shared action: `actions/code-check` holds
   `building-comments-say-why`, `actions/stamp` holds `git-slug-then-claim-number`, and `actions/ste-lint` holds
   `output-write-in-ste`. Any other `check` or `ci`
   mechanism reads claude-settings only. Probe the child for that rule, or list it as uncovered.
2. The install on this machine is live. `python3 <parent>/lint/compliance_probes.py hooks <parent>` prints `in shape`;
   it reads `${CLAUDE_CONFIG_DIR:-~/.claude}/settings.json`, the file `install.sh` writes. And
   `python3 ${CLAUDE_CONFIG_DIR:-~/.claude}/hooks/probe.py --command-file <file> --cwd <child>`, with
   the line `git reset --hard origin/main` in that file, answers `deny shared-tree`. It judges the line and never runs it.

If the install is not live, report the rule as a finding in the parent's install. If a read fails, mark the rule
`unknown`. Say in the report that this proves the install of this one machine.

Probe only what lives in the child's tree, from `probes.md` in this skill folder. A rule about
session practice, with no trace in the tree, is `n/a (session)`.

Some groups read the tree, not a rule prefix. Each comes after the rule groups:

- `Layout`: folder shape against `lint/layout.json` and the child's extras file.
- `Design`: screen readiness against `docs/design/`.
- `Copies`: copies of shared things the child holds, from the probe in `copies.md`.
- `iOS`: drift from the iOS standard of the `ios-apps` skill. A child with no iOS app is `n/a`.
- `Excel`: tracked workbook or VBA files graded on the declared kind `excel` and the shared hidden-starts and
  excel-checks actions. A child with no Excel file, or of another kind with no
  macro-capable file, is `n/a` (`probes.md`, Excel); an action that does not exist yet is `unknown`.
- `Words`: each retired word that the child's change adds, read live from the glossary check (`probes.md`, Words). Name the
  parent commit whose glossary the run read.
- `Supersede`: child text that departs from a shared rule with no known exemption named (`probes.md`,
  Supersede). A claude-settings rule wins over it. The fix goes in the child.
- `CI`: the child's workflow with an `all-jobs-passed` job, graded on its pull request run, draft skip, merge
  queue readiness, edited-tests job and hang stops (`probes.md`, CI).
- `Facts`: each `Facts:` line in the child's records, read against GitHub (`probes.md`, Facts).
- `Test-pick`: the `ci-hygiene` test-pick check on the child, which runs the child's own `select` (`probes.md`,
  Test pick). A repo it cannot grade is `unknown`.
- `Fixed-wait`: of all the child's files that `lint/find_time_pinned.py` reads, each file with a fixed sleep, a
  wall-clock assert, a test retry or a UI wait with its own bound (`probes.md`, Verification). A warning only: `strict` counts none of it.
- `Tool versions`: the tool versions the child states, against what its CI sets (`probes.md`, Tool versions).
- `Caution`: listing only, for the owner to prune. It has no grade, so it goes in the report and never into `scorecard`. Run `python3 <parent>/lint/layout.py caution <child>`
  and print the level it resolves. Then list each rule in the child's `CLAUDE.md` and `.claude/rules/` that
  restricts what Claude does with a password, a token, a login, a secret or a private datum, as
  `<file>: "<the rule, quoted>"`. Example: "Claude never types a password or token into a field". Mark a
  rule that blocks a login to the owner's own low-stakes device (Home Assistant, the speakers) with
  `blocks own login`. The owner decides which to prune. Change none of them. A file that cannot be read is
  `unknown`.
- `System acts`: listing only, never graded: it goes in the report and never into `scorecard`. It finds an act that
  differs per system and is written in more than one place. In the child, run this once for each name of `launchctl`,
  `taskkill`, `Win32_Process` and `UIPasteboard`:
  `git grep -lF -e <name> origin/main -- '*.py' '*.js' '*.mjs' '*.ts' '*.tsx' '*.swift' '*.sh' '*.ps1'`.
  Drop test files by reading each path, never by a pattern: `*spec*` also drops `harness/specimen/`. For a name left
  in two or more files, read each file and print `<name>: <file> - same act | different act | stated reason`. A stated
  reason is a comment or a record in the child that says why the copy stays. Files with the same act become one lane:
  one home that the others call (decision `tool-names-one-table`). The four names come from known children, so a
  repeated act under another name is not listed.

## 3. Run the probes

Run each probe in `probes.md` from the child's root. Run the copy probe in `copies.md` too. One bounded command per probe, and keep
its verdict, not its stream. Some probes cannot run, for example with no `gh` login or no
network. Mark each of them `unknown`, never pass or fail. Defer CI shape that the `CI` group does not grade
to the `ci-hygiene` skill, and docs staleness to the `fresh-prose` skill. Name the skill and its top finding, and do
not repeat its steps.

### The strict command

Run it last, after step 4, with the scorecard committed and a clean tree. Its output is the verdict. It is not input for
`scorecard`: pipe each probe's own output there.

`python3 <parent>/lint/compliance_probes.py strict <child root>` runs every probe but `scorecard`, and the copy
probe and `check_agent_models.py` on the child's tracked agent files, in one call (decision `strict-run`). Each `lag`
item is a miss. So is a `pinned on purpose` line whose comment cites no grant with a date, a time and quoted words.
It sets the base from the child's `origin/main` and reads `hooks`
on the parent. It also reads the hand readings (below). It prints one line per miss and per unknown, then one
line per `n/a` and per `ran` reading, then a last line with the child and parent commits.
`strict: fail` exits 1: a gap, a `known gap`, `not rolled out`, `partial`, a copy, no workflow, an exemption the child
wrote for itself, or a hand reading that is a miss. `strict: unknown` exits 2: no miss, and a row unread.
`strict: pass` exits 0. The command writes no file.

A miss that a row of the parent's `lint/compliance_exceptions.json` names prints as `excepted:` and does not fail
the run; decision `strict-run` says what a row needs.

A private repo with `requiredChecks` "none" cannot pass as it stands. In a separate local
clone, make the commit that turns CI on: the pull request and `merge_group` triggers, and `requiredChecks` `"first-proof"`.
Read the hand rows and run strict on that commit (decision `strict-run`). Do not push it. On a pass, tell the owner, and
push it on his word (decision `private-repos-no-ci`).

### Hand readings

A hand row is a row that no probe reads in full. `probes.md` (Probes per group) and skill `ci-hygiene` (Audit
a repo) mark each one `<!-- hand:<id> -->`. The marker's form is `<!-- hand:<id>[ n/a][ warn][ w<N>][ reads: <git pathspec> ...] -->`.
A `probe:<group>` row is read by the command, and a `none` row
needs no reading. Read each hand row in the child. Then add the `hand` group to the lines you pipe into
`scorecard` (step 4). `scorecard` rewrites the whole file, so pipe the `hand` lines with all the other group
lines.

```
hand: in shape - child <40-hex>, parent <40-hex>
  - <id>: pass - "<quote>" (<path>:<line>, <path>:<line>)
  - <id>: pass - "<quote of its output>" (ran <command>)
  - <id>: pass - "<subject>" (commit <sha>, <sha>)
  - <id>: pass - "<what they show>" (runs <id>, <id>)
  - <id>: pass - n/a: <reason>
  - <id>: gap - <what is missing> (<source>)
```

Keep the group line at `in shape`, also when a row is a gap: each row carries its own grade. `child` is the child's
`HEAD` when you read the rows. `parent` is the parent's `HEAD`. Commit the scorecard.
When you read only some rows again, keep the first pair and append a pair that names them, so each head that you read
stays on the line: `hand: in shape - child <A>, parent <B>; child <C>, parent <D>: <id>, <id>`. An id is named once.
Give each marked id one line. A `gap`, `partial` or `out` line is a miss. Strict checks a `pass` line.
On a row whose marker holds `warn`, a `gap`, `partial` or `out` reading, and a missing, stale or badly formed one, prints
one `warning: hand: <id>: ...` line and counts as neither a miss nor an unknown:

| Source | Strict checks |
| --- | --- |
| `<path>:<line>` | a tracked file of the child, not the scorecard. The quote, 12 characters or more, is on the first cited line. Each other cited line exists |
| `ran <command>` | the command and the quote are not empty. Strict never runs the command |
| `commit <sha>` | each commit resolves in the child. Strict does not compare the subject |
| `runs <id>, <id>` | two or more finished runs of the child's GitHub repo. It needs `GITHUB_TOKEN` or `GH_TOKEN`. On the `ci-longest-job` row, the quote also names the job that ends last in each cited run |
| `n/a: <reason>` | the row's marker ends in `n/a` |

The `waiter-loops` reading cites every line with `sleep` in the child's files that `WAITER_FILES` names
(`lint/compliance_probes.py`), tests and the scorecard aside. A loop that runs for the life of a service
that the repo ships is no waiter: the reading also cites the file that starts it as a service. With no such file, the
service exception does not apply. A loop that ends when an awaited condition holds is a waiter, in a service too.
A reading is stale, and unknown, when a file that its row's `reads:` holds, or that the reading cites, changed since
`child`, the scorecard aside. A row with no `reads:` is stale after any change. A reading is also stale when the row's text
changed since `parent` and at least one of those changes did not raise `w`. Strict names each row to read again.

To edit a hand row in the parent:

- A new or wider question: change the text and leave `w` alone.
- Adding or dropping `warn` changes no question, so no reading goes stale.
- Wording only: raise `w` by one (`w1` first), once per pull request, and only when the pull request changes no question in the row.
- A new row: its marker takes `warn` (decision `strict-run`, "The owner's rulings"), and `WARNING_STEPS` in `lint/compliance_probes.py` names the roadmap step that waits for its verdict, as for any new warning check. Add `reads:` only when no file outside it can break the answer, and add a sample path to `SHIPPED_SAMPLES` in `lint/test_compliance_probes.py`. In doubt, leave `reads:` out.

The reviewer of the child's pull request runs strict again on the same head, and reads each hand row again.

## 4. Scorecard

One line per group, in the order of step 2, then Layout, Design, Copies, iOS, Excel, Words, Supersede, CI, Test-pick, Tool versions and Facts. A warning group (Fixed-wait) gets no line:

```
<Group>: <in shape | partial | out | parent-covered | not rolled out | n/a | unknown> - <finding> (<file:line or command>)
```

Each finding cites a file or a command result. A group with mixed probes takes its worst
known score, and lists each unknown probe after it. Layout, Design, iOS, Excel, Words, Supersede, CI, Test-pick, Tool versions and Facts list each item under the
group line, with its own grade, so one score never hides a finding. A child with no extras file, or with an extras file without `"rolled-out": true`,
scores Layout `not rolled out`, not `out`, and its preview lines feed the roll-out lane. Under the group lines, name each parent rule
that no probe and no mechanism covers.

Write the scorecard to one file, the layout's `scorecard` kind (`docs/health/compliance.md`) in the checked repo. Pipe the group
lines into `python3 <parent>/lint/compliance_probes.py scorecard <child root>`. It rewrites the file in place
on each run. Never write a dated copy beside it. The file holds one table, with the columns
Group, Score, Gold standard, Gap, Source. Gold standard is `in shape`.
Write each item line after its group line. An indented item line, `- <item>: <grade> - <finding> (<source>)`, becomes its own row
after the group row above it. Its grade is the one the probe prints, such as pass, gap, partial, known gap, unknown or n/a, not a group score. An indented line with no grade
becomes a row scored `finding`. Raw probe output works too: each probe prints its group line first, then its
item lines. The script keeps under Notes every other line, and every item line above the first group line.
It drops none.

## 5. Plan

Rank the findings. First, a finding that can lose work or ship a wrong result to the person the repo
serves. Next, a finding that hides defects. Last, cost and tidiness. Give each finding one lane that a
coordinator can brief:

```
<n>. <verb-first title> - rules: <id>, <id>
   files: <child paths>
   done when: <one bounded command and its expected verdict>
```

One lane holds one finding, or the findings that change the same files. A finding that needs an
owner ruling is a question with options and a recommendation, not a lane. No lane turns CI on in a private repo before
the owner is told (decision `private-repos-no-ci`). A finding that several repos share, and that one change in
claude-settings could end for all of them, goes to claude-settings, not to a lane in each repo.
