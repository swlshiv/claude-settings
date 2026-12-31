# actions/stamp

One shared engine for CLAUDE.md's rule `git-slug-then-claim-number`. The rule: "Never
allocate a numbered record on a branch. Write a slug. Claim the number at merge." This
folder names no repo. It states record shapes, config fields, and a contract. Each repo
reads its own tree and writes its own config.

## The contract

A repo that adopts this engine meets each item below.

1. A branch writes a record with a pending marker, never a number.
2. The repo keeps one config file in its own tree, such as `.github/stamp.json`. Every
   field in it is read off the repo's own claim tool or its own tree. No field is a guess.
3. Every pull request runs mode `check`. A record numbered on the branch fails it.
4. Every push to the default branch runs mode `check` too. A pending record there fails it.
5. The claim runs before the merge, through the merge tool ("The merge tool contract" below).
6. The workflow pins this action at `@stable`.

## Record shapes

1. **Number in frontmatter only.** `id: pending` becomes `id: D-042`. The file keeps its
   name. See `examples/frontmatter.stamp.json` and
   `examples/frontmatter-prefixed-cite.stamp.json`.
2. **Number in frontmatter and in the filename.** A file `_<slug>.md` with an empty `id:`
   becomes `D42_<slug>.md` with `id: D42`. See `examples/frontmatter-filename.stamp.json`.

A shape that no config field can state is not covered. Bring it to the owner as a
question. Do not add a repo name here to fit it.

## Modes

```
node stamp.mjs --claim --base <ref> --config <path> [--root <path>]
node stamp.mjs --check --config <path> [--root <path>] [--base <ref>]
```

`--root` defaults to the current directory. It must be the root of the checkout.

**`--claim`** gives each pending record the next number for its kind, in the order the
config states. Then it rewrites each cite of the record's slug to the numbered form. It
never renumbers a record. It runs the structural checks of `--check` first. If one fails, it
writes nothing. It runs on a branch, before the merge. It needs `--base`. The next
number is above every number in this tree, in the tip of `--base`, and in every commit of the
history of `--base`. It is also above each `RETIRED` list of both. So a number that the base
took since the cut, or that a record once held and lost, is never reused. A base that git
cannot read stops the run before it writes. So does a shallow clone, or a history git cannot
read: a cut-short history could hand out a low number. The message names the fix, which is
to fetch full history (`fetch-depth: 0`). When it claimed something, it runs
the config's `regenerate` command, and its last line is `Record-claim: <ids>`. The caller
puts that line in the claim commit as a trailer.

**`--check`** writes nothing. It refuses these states on every branch:

- a malformed record, which is neither pending nor numbered
- a duplicate id or a duplicate slug
- a cite that resolves to no record
- a marker that the config lists in `unclaimed`

It asks one more question, and the question depends on the branch.

- **On the default branch**, it refuses any pending record, HEAD's own included. The
  claim runs before the merge, so a pending record there was never claimed.
- **Off the default branch**, it compares this tree with the base tree. It asks the
  question for both shapes, with the same loader that reads this tree. It refuses
  these states:
  - A record whose number in this tree is not its number in the base tree. This catches a
    new record with a number. It also catches a record that was pending on the base and
    has a number now.
  - A renamed record. The base holds the same number under another key. The message says
    that the record was renamed, and it names the old key and the new key. The fix is to
    restore the old key. One rename passes: the same kind and number, the old key gone, git
    pairs the two files as a rename, and the file name without `.md` goes from over 32 characters
    to 32 or fewer. The limit is `MAX` in `lint/check_record_slugs.py`.
  - A number removed from a `RETIRED` list. The list is append-only.

  One exception to the first state. A number that a commit with a `Record-claim: <ids>`
  trailer added is accepted when the base ref, tip and history, never held it. The same commit
  must add the number itself: its parent lacks the number, and it holds the number. A later
  edit of a number that another commit wrote is not vouched for. A number with no trailer stays refused. A number that the
  base ref took after the claim, or held before it, is refused, and the fix is to claim again.

  A record may be deleted. The check does not refuse a removed record. Its number stays
  taken, because the claim reads the highest number ever used from the history of the base
  ref. A kind that keeps a `RETIRED` list works as before (see "The retired-numbers list").
  Known gap: after a kind's folder or file is moved, numbers used under the old path are not
  seen. Check those numbers by hand.

A pull request checkout is always off the default branch. The engine knows it is one when
`GITHUB_BASE_REF` is set, or when `GITHUB_REF` starts with `refs/pull/`.

The base ref is the first of these that is set: `--base <ref>`,
`origin/$GITHUB_BASE_REF`, or `origin/<defaultBranch>`. The base tree is the merge base of
HEAD and that ref. The tip of the ref is not used. The tip can hold the same number for a
different record, and then the defect does not show.

**A base that cannot be read is never a pass.** These states make the base unreadable. The
ref is missing, or it has no merge base with HEAD. The config has no `defaultBranch` and no
`--base` is given. The tree has no git. The result then depends on where the check runs:

- **In GitHub Actions** (`GITHUB_ACTIONS` is `true`), `--check` exits 1. The message says that
  the read could not run, and it names the remedy.
- **Everywhere else**, `--check` prints a line that starts with `UNKNOWN:` and names the same
  remedy. It exits 0. It does not print the line that says the records are in order.
  A caller that runs `--check` outside Actions, such as the merge tool, must read an
  `UNKNOWN:` line as a failure. The exit code 0 does not mean a pass.

The remedy is to fetch the base branch with its history, or to pass `--base <ref>`. A check
job needs `actions/checkout` with `fetch-depth: 0`. A shallow fetch of the base is not
enough, because git must find the merge base of HEAD and the base ref.

**Record identity across the two trees.** A record is the same record when it has the same
kind and slug. Its key is the slug. A branch that changes the slug of a numbered record is
refused, save the one rename of a long name above. A rename of a file with the same slug passes.

## The retired-numbers list

A kind may keep a file named `RETIRED` in its `folder`. It has no extension, so the
`filePattern` never reads it as a record. Write one line for each retired number. A line
starts with the id, as the kind renders it (`D-012`, or `D12`). It may then hold the last
title, after a space. The engine skips a blank line. It refuses any other line that does not
start with an id.

```
D-012 A decision that no longer governs
D-013
```

The rules:

- The list is optional. A branch may delete a numbered record with or without it.
- The list is append-only. A number the base list names must stay in this list.
- The allocator counts a listed number as taken, in both `max_plus_one` and `lowest_free`.
  So a deleted top number is never given out again.
- A number that is in the list and still held by a record is refused. Remove one of them.

## The config file

The config is JSON. `loadConfig` rejects a missing required field before it reads the
tree. A default applies when a field is not set.

### Top-level fields

| Field | Shapes | Meaning |
|---|---|---|
| `format` | all | Not set. `"heading"` is retired, and a config that sets it is refused. |
| `regenerate` | all | Your own generator, a shell command. `--claim` runs it after the claim. |
| `defaultBranch` | all | The default branch name. `--check` needs it to find the branch. Without it, `--check` needs `--base` or `GITHUB_BASE_REF`. |
| `kinds` | all | A list of record kinds. It must not be empty. |
| `cite` | all | How a cite of a slug is found and rewritten. Omit it if the repo cites by path. |
| `unclaimed` | all | Markers the engine refuses and never numbers. |

### Kind fields

| Field | Default | Meaning |
|---|---|---|
| `id` | required | A label for log lines and record keys. It is not read from a file. |
| `folder` | required | The folder that holds the records. Only files directly in it are read. |
| `filePattern` | `*.md` | Which files in `folder` are records. |
| `excludeFiles` | `[]` | Globs of files in `folder` that are not records, such as an index. |
| `prefix` | required | The id prefix, such as `D`. |
| `pad` | `0` | The number width. With `pad: 3`, `{prefix}-{n}` renders `D-042`. |
| `idTemplate` | required | How an id is written and read back. It uses `{prefix}` and `{n}`. |
| `pendingRegex` | required | The frontmatter line that marks a pending record. |
| `location` | `frontmatter` | `frontmatter` or `frontmatter+filename`. |
| `filenamePendingPrefix` | `_` | Shape 2. The filename marker of a pending record. Shape 2 reads the pending state from the filename only. |
| `filenameTemplate` | required for shape 2 | The numbered filename. `{rest}` is the pending name without its marker. |
| `order` | `date` | The claim order: `date`, `merge` (the order of first-parent adds in git), or `filename`. |
| `numbering` | `max_plus_one` | `max_plus_one` never fills a gap. `lowest_free` fills the lowest gap first. |
| `allowRanges` | `false` | Set it when an id can hold more than one number, such as `D-044 to D-046`. The engine counts each number. It never writes a range. |
| `slugField` | `slug` | The frontmatter field that holds the slug. |
| `dateField` | `date` | The frontmatter field that `order: "date"` reads. |
| `glossField` | `title` | The frontmatter field that `{gloss}` renders. |
| `requireFieldsOnPending` | `[]` | A pending record without one of these fields is malformed. |
| `filenamePad` | the kind's `pad` | Shape 2. The number width in the filename, apart from the id. With `pad: 0` and `filenamePad: 3`, the id is `D2` and the file is `D002_...md`. |
| `pathCite` | not set | A regex for a path cite of a pending record. `{token}` is the slug. The match becomes the bare id, with no `cite.template`. In a file that `glossFirstUse` names, that id gains a gloss like any other claimed cite. It needs `cite`, which names the files it reads. The longest slug is tried first. |

### Cite fields

| Field | Default | Meaning |
|---|---|---|
| `pattern` | required | A regex for the full span that the rewrite replaces. Write it for that span only. Text around it stays. |
| `slugGroup` | `1` | The capture group that holds the slug. |
| `prefixGroup` | not set | The capture group that holds the prefix, for a cite that names its kind, such as `D‹slug›`. A cite whose prefix does not match its record stays as text. |
| `template` | required | The numbered form. It uses `{id}`, `{gloss}`, and `{title}`. |
| `form` | not set | The cite form as a literal, with `{slug}` and `{prefix}` filled in, such as `{prefix}‹{slug}›` or `[[{slug}]]`. The near-miss check names it in its remedy. Without it, the remedy points at `pattern`. |
| `scanGlobs` | `["**/*.md"]` | The files the rewrite and the dangling-cite check read. |
| `excludeGlobs` | `[]` | Files that neither reads. |
| `glossFirstUse` | `[]` | Globs of files. In each, a claimed cite gains ` (gloss)` at its first use in a paragraph. The gloss is the first six words of the record's `glossField`, with `(`, `)` and backticks dropped. A blank line or a bullet starts a paragraph. A cite already followed by ` (` is left alone, and so is one followed by `, title words`. A cite followed by a comma and another cite claimed in this run, or by `, and` or `, or`, still gains its gloss. A comma then a cite of a record numbered earlier stays unglossed, as before. A heading line is skipped. Only a file that `scanGlobs` also names is read. |
| `stemLines` | `[]` | Entries `{ "files": [globs], "line": "<regex>", "kinds": [kind ids] }`. On a line of a listed file that matches `line`, a cite of a listed kind is written as the stem of the record's new file name, not as `template`. Any other cite takes `template`. |

The near-miss check flags a record's prefix letter and known slug in a wrapper that is not the cite form, such as ``D`slug` ``. It skips ``` and ~~~ fences only.
Both checks use one CommonMark fence rule. A fence has 0-3 columns of indent past the content column of its blockquote or list item, such as column 4 under `10.`. A tab counts to the next multiple of 4. A top-level line with 4 columns of indent, or a tab, is an indented code block, not a fence.
The dangling-cite check skips frontmatter, fenced blocks, code spans, and link targets. A
file that teaches the cite syntax in plain text needs an `excludeGlobs` entry. Find each
entry from a refusal of `--check` on your own tree. Do not guess the list.

### Unclaimed fields

| Field | Default | Meaning |
|---|---|---|
| `unclaimed[].folder` | required | The folder whose `.md` files are read. |
| `unclaimed[].pattern` | required | A regex with the flags `gmu` and a named group `(?<slug>...)`. |
| `unclaimed[].message` | required | The text of the refusal. |
| `unclaimed[].label` | not set | When set, the refusal names `<label> <slug>`, not the matched line. |

Use `unclaimed` for a marker that your repo has no claim rule for yet. `--claim` and
`--check` refuse it before they write anything.

## The composite action

```yaml
uses: swlshiv/claude-settings/actions/stamp@stable
```

**Pin it at `@stable`. Never use `@main`.**

### Inputs

| Input | Default | Meaning |
|---|---|---|
| `mode` | `check` | `check`, the only mode. Any other value is refused. |
| `config` | required | The config path, from the repository root. |
| `base` | empty | The base ref, passed to `stamp.mjs` as `--base`, and only when it is set. When it is empty, the engine picks the base itself. |

**Mode `check`** runs `stamp.mjs --check --config <config>` and nothing else. When `base` is
set, it adds `--base <base>`. It needs no default branch, no commit, and no push.
It works with `contents: read`. Its checkout needs `fetch-depth: 0`. A shallow fetch of the
base is not enough.

```yaml
name: records
on:
  pull_request:
  push:
    branches: [main]
env:
  GIT_HTTP_LOW_SPEED_LIMIT: "1"
  GIT_HTTP_LOW_SPEED_TIME: "600"
jobs:
  check:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8 # v5.0.0
        with:
          fetch-depth: 0   # the base tree, the merge base, and the default-branch question
      - uses: swlshiv/claude-settings/actions/stamp@stable
        with:
          mode: check
          config: .github/stamp.json
```

## Adoption checklist

Do each step in your own repo, from your own tree.

1. Pick the shape that your records have. Start from the example with that shape.
2. Measure each field from your own claim tool. Read `numbering`, `order`, the pending
   marker, the id form, and the cite form from its source. Do not copy a value from an
   example.
3. Set `regenerate` to run your own generators, such as an index or a manifest append.
   Adoption must change nothing else in the tree.
4. Run `--claim --base <ref>` on a copy of your tree. Compare the result with your own claim
   tool's result on a second copy. Each difference is a field to fix, or a question for
   the owner.
5. Run `--check` on your tree. Read each refusal. Add an `excludeGlobs` entry only for a
   file that teaches the cite syntax.
6. Retire each step that claims a number on a branch, such as a claim in a merge script.
   Mode `check` refuses each number that a branch writes.
7. Add the check job to your workflow. Pin it at `@stable`. Run it on every pull request and on every
   push to the default branch. `--check` on the default branch refuses any pending record.

## The merge tool contract

The command `merge` (`merge/merge.py`, see the claude-settings README) claims before the
merge, on the pull request branch. Main never holds a pending record. A repo that moves to it
meets each item below. What the tool does when it runs is written in `confirm` in
`merge/merge.py`, and in the decisions that the README names.

1. One config file holds everything: `.github/stamp.json`. The command reads it from the pull
   request's base branch, never from the local checkout. A different path goes in `--config`.
   The `merge` block is optional. Defaults and refusals: `load_config` in
   `merge/merge.py`.
2. `merge.method` is `merge`, `squash` or `rebase`. Read it from the repo's own merge history
   before you set it. `merge.deadlineMinutes` is the longest that one wait for checks may last.
3. `merge.requiredChecks` is `"protection"` (the default), `"none"` (a repo with no required check, which reads neither ruleset nor protection), `"first-proof"` (a repo whose CI runs on its base: confirm needs a proof of the head, the green all-jobs-passed rollup or a lane-lint PASS), or a list of check names.
   `"protection"` reads the ruleset of the pull request's base first, then its classic branch protection. If the list is
   empty or cannot be read, the command stops before the claim push. A repo with no branch
   protection on a base, such as an integration branch, must write the list.
4. `merge.ignoreChecks` is an optional list of `{"name": "...", "reason": "..."}`. The wait
   leaves out a check named there, and the output names it. A name that is also a required
   check refuses the config.
5. `merge.afterMerge` is a list of shell commands. Each runs with `bash -c` in the repo root,
   after the local base branch moves. `merge.deleteBranch` is a boolean. When it is true, the
   command deletes the head branch on origin after the merge. It deletes the local branch too,
   unless a worktree holds it or it has local-only commits. It deletes no other branch
   (decision `merge-deletes-batch-lanes`: a merge deletes its own branch only).
6. `merge.keepBranches` is an optional list of branch names. The merge tool checks it for a valid shape, and its
   branch delete does not read it (debt `long-lived-head-lost-in-batch`).
7. `merge.standingGrant` is an optional boolean, read from the base branch. It is the owner's
   standing merge grant for the repo: `standing-merge-grant`, the coordinator's standing merge grant.
   Absent means true. When it is false, a cloud session's `merge <pr> --confirm` stops.
8. `merge.readyChecks` is an optional list of step names. A bare name is a step of the repo's `checks` job. `<job>:<step>`, such as
   `checks-10:project-ops skill scaffold suite`, is a step of another job. On a draft, `merge <pr> --confirm` runs
   them through one `bin/ci-job <job> --step NAME ...` per job, jobs in the order the list first names them, before any push and before the ready mark. A FAIL or unknown stops the
   draft: `lanes-run-no-full-ci-job`, a lane runs no full CI job. Absent: no ready check runs, and one line says so.
   With the list present, the same run also reads two more checks: the debt-close lint and the open-PR clash. That run is the pre-ready run:
   `merge <pr> --ready`, or `--confirm` on a draft.
   The clash compares the PR's head with every other open PR on its base. It counts a clash only with a PR that is not a draft.
   A draft is read by its changed files alone, with no merge-tree. A file it shares with the head is a report line: `#N shares files: a, b`.
   One switch sets that: `PRE_READY_CLASH_SCOPE` in `merge/merge_ready_pass.py`.
   The pre-ready run covers the declared steps, the debt-close lint and the open-PR clash. The project-ops scaffold suite lives in the `checks-10` job and is a
   declared step: `checks-10:project-ops skill scaffold suite`. A job's steps are read from that job's own ci-job lines. The state of the run is fail over unknown over pass.
   It reads the list through the merge tool's own host,
   GitHub REST `GET pulls`, which a lane or a runner can call. A PR whose changed paths meet none of this head's is skipped before any merge-tree.
   A draft whose changed files cannot be read (its head is not in the clone) reads `unknown open-PR clash`, never a pass.
   A head that conflicts with its base reads `unknown open-PR clash` too: its clashes would come through the base.
   The run prints one line per check: `pass NAME`, `fail NAME: why` or `unknown NAME: why`.
   Each declared step reads from its own ci-job line: a PASS stays a pass beside a FAIL in a failing run, and a step ci-job printed no line for reads `unknown`, even when ci-job exited 0.
   A SKIP line (the step ran and skipped tests, exit 0: `bin/ci-job` verdicts) reads pass.
   A PR whose base is not the default branch is checked on the merge of its head with that base.
   `merge <pr> --fast-checks` is the same run on a dry merge of the PR onto its base:
   a temporary worktree and one commit object, no ref. It takes no lock, pushes nothing, marks nothing ready, posts no comment
   and builds no records page. It exits 0 only when every line is a pass. With no `merge.readyChecks` it prints
   `unknown pre-ready: no merge.readyChecks declared` and exits 1: a run that checked nothing is not a pass.
   "Read-only" names what it does not do: no push, lock, ready mark, comment or ref. It still writes:
   the fetch writes `refs/remotes/origin/*` and `FETCH_HEAD`, `git worktree add` writes `.git/worktrees/<name>` (removed at the end),
   and the dry merge adds merge-tree and commit-tree objects to the object store.
   Cost: one ci-job run, one debt-close lint and one list read (a page per 100 open PRs). The debt-close lint makes a scratch worktree
   and runs one Retire test for each closed debt (`lint/check_debt_retire.py`).
   One fetch of every branch head, one `git diff` per other open PR on the base, a merge-tree per overlap, and two worktrees (the dry merge and the debt lint's scratch).
   The files written are ci-job's log and the temporary worktrees.
   Under `requiredChecks` `"none"`, a lane-lint PASS counts only with its `Ready checks: PASS` line. `merge <pr> --ready`
   adds that line once the steps pass, and `merge --lane-lint <pr>` runs them itself on a pull request that is no draft
   (decision `private-repos-no-ci`).
9. `merge.lintSuites` is an optional list of step names, read as `merge.readyChecks` reads them: a bare name is a step of the repo's `checks` job, and `<job>:<step>` is a step of another job. Local lane lint (`merge --lane-lint`) runs each listed step the change reaches, whatever its language. It reads the list from the tree under test, not from the base that item 1 names. A listed name the workflow lacks is a FAIL. Absent or empty: nothing is listed (decision `lanes-run-no-full-ci-job`).
10. `merge.lintJobs` is an optional list of job names, the lint family: the jobs that hold the repo's lint steps, when it splits them over more than one job. Local lane lint (`merge --lane-lint`) runs `bin/ci-job <first name> --lint`, which also plans and runs the lint steps of every other job in the list, from one selector pick. It reads the list from the tree under test. A name the workflow lacks is a FAIL; a job on a runner that is not `ubuntu-*` is unknown; a value that is not a non-empty list of names stops at preview. Absent: the family is `["checks"]`, the job named on the command line (decision `lanes-run-no-full-ci-job`). A new key lands after the merge tool that reads it is on the stable branch (decision `config-lands-after-its-reader`).
11. `merge.readyDiffSkip` is an optional object that maps a `merge.readyChecks` row, spelled as `readyChecks` spells it, to the reason that row cannot run on a lane's laptop tree. `bin/cheap-lints --diff <base>` runs every `merge.readyChecks` row except these, through the same pre-ready path, with the base the PR targets: the diff run holds no list of its own. Absent: it runs every row. The merge tool checks the shape: each key is one of the `readyChecks` rows and each reason is a non-empty string. Add the key in a second pull request, after the stable branch holds the tool that reads it (decision `config-lands-after-its-reader`).

## Adoption checklist, the merge tool

Do each step in your own repo, from your own tree.

The config file is optional for merge. With no `.github/stamp.json`, merge uses the defaults
(`load_config` in `merge/merge.py`) and claims no numbers. If the
repo has numbered records, or needs a non-default method, deadline, required checks or
`afterMerge`, do the steps below.

1. Do steps 1 to 5 of the engine checklist above, so the config reads your tree correctly.
2. Add the `merge` block. Read `method` from the repo's merge history. Set
   `deadlineMinutes` to at least the largest job cap in any workflow file plus 5. The merge
   tool waits that long anyway and names the fix.
3. Set `requiredChecks`. For a branch with protection, use `"protection"`. For a repo whose base runs CI with
   no protection, use `"first-proof"`. Otherwise name the checks in a list.
4. Add each command that must run after the merge to `afterMerge`, such as a sync of a
   primary checkout. Each exits 0 on a run with nothing to do.
5. Set `regenerate` in the config, not in the workflow input. The claim runs it in the
   same commit.
6. Switch the workflow. Run mode `check` on every pull request, and on every push to the
   default branch, with `contents: read`.
7. Retire your own claim step, such as a claim in a merge script. Keep a wrapper that
   passes its arguments through and adds nothing. Remove any other.
8. Run `merge <pr>` with no flag on a real pull request. Read the preview. Then run one real
   merge with `--confirm`.
9. Check that the default branch holds no pending record after the merge.

## Tests

```
node actions/stamp/test_stamp.mjs   # the engine: numbering, rename, cite rewrite, --check
bash actions/stamp/test_action.sh   # run.sh, mode check, against a real git remote
```

Both build their own temporary folders. Neither reads or writes this repository's own
tree. Both run in `checks`, `checks-windows`, and `checks-macos` in
`.github/workflows/checks.yml`.
