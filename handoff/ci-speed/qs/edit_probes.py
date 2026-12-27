import re

s = ''


def load(p):
    global s
    s = open(p).read()


def r(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:100])
    s = s.replace(a, b)


def row(marker, text):
    """Replace the one table row that ends with `marker`."""
    global s
    lines = s.split('\n')
    hit = [i for i, line in enumerate(lines) if line.startswith('| ') and marker in line]
    assert len(hit) == 1, (marker, hit)
    if text is None:
        del lines[hit[0]]
    else:
        lines[hit[0]] = text
    s = '\n'.join(lines)


P = 'skills/compliance-check/probes.md'
load(P)
r('| a Haiku model in agent frontmatter |', '| a Haiku model in agent frontmatter. A child that tracks no `.claude/agents/*.md` is n/a: do not run it |')
row('hand:readme-serves-person', "| Outcomes | Read the child `CLAUDE.md` and README first screen. Run `ste_lint` on both | rules name the person served; README passes `fresh-prose`; no line of `CLAUDE.md` states a fact about merges, session roles or CI triggers that claude-settings or the child's own workflows have changed <!-- hand:readme-serves-person --> |")
r("restates .` reads the same child files for a unit", "restates .` reads the child's rule files for a unit")
row('hand:tests-first', '| Roles | `git log --oneline -40 origin/main`, and the commits of its last few pull requests | each product change has a test commit before it, or a `Red-run:` line that names a run <!-- hand:tests-first --> |')
row('hand:model-raise', "| Roles | `grep -nE -e 'SUBAGENT_MODEL' -e '_agentCapUntil' .claude/settings.json .claude/settings.local.json` | no hit; or a raise of the agent model whose `_agentCapUntil` is in the future and at most 24 hours ahead <!-- hand:model-raise n/a --> |")
row('hand:stash-empty', None)
r('and `hang-stop` pass, or wait for compliance; `edited-tests` may be n/a <!-- probe:ci -->', 'and `hang-stop` pass; `edited-tests` may be n/a. A private repo with CI off may wait for compliance, and strict counts that wait as a miss <!-- probe:ci -->')
row('hand:main-by-pr', "| Git | `gh api \"repos/{owner}/{repo}/pulls?state=closed&per_page=20\"` (read `merged_at`); `git log --first-parent --no-merges --oneline -20 origin/main`; `git grep -nE -e 'gh pr merge' -e 'enablePullRequestAutoMerge' -e 'pulls/[^ ]*/merge' -- ':!*.md'`, tests aside | `main` moves only by PR, and no workflow or script merges a PR or arms auto-merge outside the merge tool. One that does passes only where a record of the child quotes the owner's ruling for it <!-- hand:main-by-pr --> |")
row('hand:branch-protection', '| Git | `gh api repos/{owner}/{repo}/rules/branches/main` first, then `gh api repos/{owner}/{repo}/branches/main/protection`; `merge.requiredChecks` in `.github/stamp.json` | deletion and force-push of `main` are each blocked: by a `deletion` and a `non_fast_forward` rule, or by classic protection whose `allow_deletions` and `allow_force_pushes` are false (decision main-branch-protection). Neither one is a gap, and a 403 is unknown. The fix is `protect.py`, from the owner\'s computer. `requiredChecks` is `"first-proof"` (CI is live on the base), `"none"` (it runs no CI) or `"protection"` (GitHub holds the list). When it is a list, and GitHub names a list that is not empty, the two are equal, else `merge` refuses. No `stamp.json`: no comparison <!-- hand:branch-protection --> |')
row('| Tokens | none: session practice', '| Tokens | read the child `CLAUDE.md` section by section, and the front matter of each `.claude/rules/*.md` | a section that matters only under one folder is a path-scoped rule, unless a session needs it before its first file read (rule `tokens-folder-rules-load-by-path`) <!-- hand:folder-rules n/a --> |')
r("`git ls-files '*test*'` against product files", "`git ls-files ':(icase)*test*'` against product files")
r('list the screens, if any, and the sizes and themes they ship in | a check per screen', 'list the screens, if any, and the sizes and themes they ship in. Read `$P/docs/design/checklist.md` for each | a check per screen')
r('basename -s .md decisions/*.md', 'basename -s .md docs/decisions/*.md')
r('(skip hex words with no digit). Run all from the records parent |', "(skip hex words with no digit) |")
r('''The probe reads tracked files only, so an untracked folder is not there.
''', '''The probe reads tracked files only, so an untracked folder is not there.

A child with a waiting page keeps a copy of its text on its record branch. `missing waiting copy: <path>` (exit 1) says
that the branch has none. `unknown - waiting copy: no record branch` says that this clone has no such branch: fetch it.
''')
r('| `layout: not rolled out` | the child has', '| `layout: not rolled out` | the child has')
r('Then mark `docs/design/checklist.md` for each route in `shoot.json`, at each size and theme.', "Then read `$P/docs/design/checklist.md` for each route in `shoot.json`, at each size and theme, and put the result in the\n`screen-checks` reading. Edit no file for it.")
r('The lowest iOS, the tokens and the test style are read by hand in a repo visit.', 'The lowest iOS, the tokens and the test style are read by hand in a repo visit. Strict does not ask for them.')
r('    runs-on: ubuntu-latest\n    timeout-minutes: 60\n    permissions:', '    runs-on: ubuntu-latest\n    permissions:')
r('`word (prose)` name is read in paths, anchors and slugs only, never in a code name. Prose is not read.', '`word (this sense)` name is read in paths, anchors and slugs only, never in a code name. Prose is not read.')
r('not inherited by the worker". A paragraph', 'not inherited by the worker". Two forms are no cue: "instead of" before copying, restating, repeating or pasting, and\n"override" in backticks or after "owner\'s". A paragraph')
r('''is read by hand, and so is hook
and code text.''', '''is read by hand, and so is hook
and code text. Strict does not ask for that reading.''')
r("`$PY $P/lint/compliance_probes.py aligned .` runs in a pull request, with `BASE_SHA` set (the action sets it to the base branch).", "`$PY $P/lint/compliance_probes.py aligned .` runs in a pull request, with `BASE_SHA` set (the action sets it to the base branch).\nOutside one, on a branch: `BASE_SHA=origin/main $PY $P/lint/compliance_probes.py aligned .`. At `main`'s tip it proves nothing.")
r('A file with no `hooks` key compares as empty hooks.', 'A file with no `hooks` key compares as empty hooks. `in shape` compares the entries. It does not look for the script of each entry.')
r('whose action is not in the bookkeeping list is not excused. Any other job on a draft, such as a lint job, is\nunknown, and so is an `if:`', 'whose action is not in the bookkeeping list is not excused. On a runner that is not a Mac, a shared lint action\n(`CI_DRAFT_LIGHT_USES` in `lint/compliance_probes.py`) is light too. Any other action or `run:` step on a draft is\nunknown, a lint command too: read it for the hand row `ci-heavy-on-draft`. Also unknown is an `if:`')
r('''## CI

`$PY''', '''## Facts

`$PY $P/lint/compliance_probes.py facts .` reads each `Facts:` line of the child's records and asks GitHub whether it is
still true (decision `facts-line-checks-state`). It needs `GITHUB_TOKEN` or `GH_TOKEN`, and an origin on GitHub: without
them it is `unknown`. A false fact is a gap. The fix is the record: state what is true now.

## CI

`$PY''')
open(P, 'w').write(s)

P = 'skills/ci-hygiene/SKILL.md'
load(P)
r('''   edited-tests job, which has a workflow file of its own and runs on drafts only.
''', '''   edited-tests job, which has a workflow file of its own and runs on drafts only. A workflow of its own that starts no
   test is no finding either: the `cancel-on-close` one (step 4) and the `claude-md-cites` one.
''')
r('''   In a repo with a merge queue, the queue ruleset must require `all-jobs-passed` (owner, 2026-12-22 15:06 CST; decision `main-branch-protection`).''', '''   In a repo with a merge queue, the queue ruleset must require `all-jobs-passed` (owner, 2026-12-22 15:06 CST; decision `main-branch-protection`).
   A public repo whose workflow is ready for a queue (item 4), and whose `main` has no `merge_queue` rule, is a no: every
   repo's `main` gets a queue by that ruling. A private repo waits (debt `private-repo-queue-clash`).''')
r('''   edited-tests workflow (`snippets.md`, "Child's edited-tests job") serves drafts only, so it must leave out
   `ready_for_review`.''', '''   edited-tests workflow (`snippets.md`, "Child's edited-tests job") serves drafts only, so it must leave out
   `ready_for_review`. The `cancel-on-close` workflow starts on `closed` only, and `claude-md-cites` adds `edited`.''')
r('''   `grep -n "uses:" .github/workflows/*.yml` and read each line.''', '''   `grep -n "uses:" .github/workflows/*.y*ml` and read each line. Run `git grep -nE 'claude-settings/[0-9a-f]{40}' -- .github`
   too: a claude-settings file fetched at a fixed commit goes stale in the same way. Read it from the folder that a
   `uses: ...@stable` step downloads. A job that holds signing secrets may keep its pin, with the reason beside it.''')
r('''14. Does no `run:` pipe a check into `tail` or `head` without `set -o pipefail`? Run
    `grep -nE "\\| *(tail|head)" .github/workflows/*.yml`. Read each hit. A version print that decides
    no verdict is not a finding.''', '''14. Can each check step turn its job red? Run `grep -nE "\\| *(tail|head)" .github/workflows/*.y*ml`. A `run:` that pipes a
    check into `tail` or `head` without `set -o pipefail` is a no. Run `grep -nE -e "continue-on-error" -e "\\|\\| *true" .github/workflows/*.y*ml`.
    A check step with either one is a no, unless a comment or a record says that it is advisory. Read each hit. A version
    print that decides no verdict is not a finding.''')
s = re.sub(r'(`grep -n[^`]*) \.github/workflows/\*\.yml`', r'\1 .github/workflows/*.y*ml`', s)
r('''such as a config file. Print every test. The line then shows as `shared`,''', '''such as a config file. Print every test. A strict compliance run still counts a `shared` line as a miss, until the
      owner grants a row in the exceptions list (decision `strict-run`). The line then shows as `shared`,''')
open(P, 'w').write(s)

P = 'skills/ci-hygiene/snippets.md'
load(P)
r('''- `scope-skips` names exactly the jobs whose `if:` has the `pr_full` clause.
''', '''- `scope-skips` names exactly the jobs whose `if:` has the `pr_full` clause.
- On a draft, a lint step that uses a shared lint action passes the compliance `ci` probe. A `run:` lint reads unknown
  there, so a strict run needs its hand reading.
- Add the `ci-done` job where sessions wait on this repo's CI (`SKILL.md`, "Opt-in templates").
''')
open(P, 'w').write(s)
