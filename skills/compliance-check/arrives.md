# compliance-check: what reaches a child repo by itself

Read this first. The best way for claude-settings to reach a repo is with no act in that repo. The compliance check
is for the rest. Add a new shared thing to the first table that can hold it, in this order.

## By itself, with no file in the repo

One install per computer, or one setup script per cloud environment, gives each session in any repo:

- the rules (`CLAUDE.md`), the output style, the glossary and the decision records, through a pointer to the checkout;
- the agents, the skills and the settings;
- every guard and session hook, and the tools in `~/.claude/bin`, such as `merge`, `lease`, `mail` and `verdict`;
- updates: a session start moves the install to the `stable` branch;
- two lines at session start: the names of the owner's standing grants, and the setup that the repo still lacks. The
  second line prints only when something is missing, or says `unknown` when the check could not finish.
  `python3 <parent>/lint/compliance_probes.py lag .` prints each item with its fix.

It does not reach a CI run, a person's own git commands, or a tool other than Claude Code. A cloud environment with no
setup script gets nothing, and only the owner can add the script. When the setup script runs and the install fails, the
session first reads a notice that says so, unless the environment has a `~/.claude/CLAUDE.md` of its own.

## By one line in the repo, then by itself

| Thing | The line | With no line |
| --- | --- | --- |
| Shared CI checks | `uses: swlshiv/claude-settings/actions/<name>@stable` in a workflow | the check does not run there, and nothing says so |
| New shared checks on a child's rule text | none more: they are steps of `actions/claude-md-cites`, so a repo that calls it gets each new one | as above |
| Folder layout | `"rolled-out": true` in `.claude/layout-extras.json` | each tool reads the old folders |
| Setup of a worktree or a cloud clone | hooks that call `session-setup create` and `session-setup start`, with the steps in `.session-setup.json` (decision `worktree-setup-is-per-repo`) | no setup runs. A hook of the repo's own that sets up reads as a `start-hooks` warning until a record names it |
| Merge settings | the `merge` block of `.github/stamp.json` | the merge tool uses its defaults, and refuses where it must know more |

## By a tool of ours, when a session runs it

| Thing | The tool | With none |
| --- | --- | --- |
| Roadmap branch, session roles, pull request template | skill `project-ops`, on the owner's grant | no roadmap and no triage |
| Waiting page | skill `waiting-page` | questions stay in the chat |
| Plain-English map | skill `plain-english-map` | `docs/map/` is absent |
| iPhone app wiring | the starter of skill `ios-apps` | by hand |
| Merge queue on `main`, with `all-jobs-passed` required | `protect.py --repo <owner>/<name> --check all-jobs-passed --queue --confirm` of skill `project-ops`, from the owner's computer | a pull request merges on the merge tool's own proof |

## By hand, in each repo

No tool of ours does these, so the compliance check looks for them:

- what the repo is: its own `CLAUDE.md`, its kind and visibility, its protected paths, its app settings;
- the workflow files: which jobs it needs, on which runner, and which tests run before a merge. In a private repo with
  CI off, `merge.readyChecks` and `merge.lintSuites` name those tests. With neither, a merge runs no test;
- a line in `docs/children.txt` and a replay profile in `hooks/mutate_guard.py`, both in claude-settings;
- a block on deletion and force-push of `main`, from the owner's computer. In a repo with a queue, `protect.py` without
  `--queue` writes it, with `all-jobs-passed` required. In a repo with no queue no tool writes it, because that check must
  not be required there (decision `main-branch-protection`): a session on the owner's computer sets the two rules by
  REST. With neither a ruleset nor classic protection, only Claude's own guard protects `main`;
- Actions secrets and repo settings on GitHub.

## A new repo, in order

1. Push `main` to GitHub. Clone it, so that `origin/HEAD` is set.
2. In claude-settings, by one pull request: `python3 lint/children.py add <owner>/<name> <YYYY-MM-DD>`, and a
   `REPLAY_PROFILES` entry in `hooks/mutate_guard.py`.
3. Write the core files that `lint/layout.json` lists, and `.claude/layout-extras.json` with `rolled-out`, `visibility`
   and `kind`. Name each own folder there, a `tests/` folder too.
4. Add the workflows of skill `ci-hygiene` and `.github/stamp.json`. An iPhone app starts from skill `ios-apps`. In a
   private repo the workflows start by hand only, and `merge.requiredChecks` is `"none"`, until the repo passes step 6
   and the owner says yes (decision `private-repos-no-ci`).
5. From the owner's computer: block deletion and force-push of `main`. A public repo also gets its merge queue, once a
   workflow has a `merge_group` trigger. A private repo gets no queue yet (debt `private-repo-queue-clash`).
6. Run this skill. Read the hand rows last, on the commit that the strict command will judge.
