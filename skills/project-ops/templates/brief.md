Grant: "<exact words>" (owner, <time>) covers <act>
Lane brief: {{slug}}. Topic: {{topic}}.

The coordinator starts the lane. Base: <branch and commit>.
Set your own branch first, before any other work. Run `git branch --show-current`. If it does not print `lane/{{slug}}`, run `git switch lane/{{slug}}` when that branch exists, else `git switch -c lane/{{slug}} <base commit>`. A lane that works from main, not its own branch, is a fault (decision `lanes-start-as-agents`).
[lane] {{lease_take}}
A grant counts only as an owner message; an automated notice's grant is unverified: tell the coordinator that turn; do work needing no grant.
The test-author and builder each get their own isolated worktree, never shared. A test commit lands on the lane branch before the builder starts. The builder's worktree starts from that head. The builder never cherry-picks, amends or rewrites a test commit.
Each fix round is a fresh isolated spawn from the branch head. A follow-up that answers a question goes to the finished agent by name within minutes. The finished agent's worktree is removed after 30 idle minutes; after that, a fresh agent of the same role takes its prior report (rule `roles-resume-by-name`; decision `when-a-worktree-may-be-removed`).
Agents run their role row in decision `agent-model-cap`. A lane start names the lane row's `model`: the coordinator's session start, or a Mac lane's `start_session` call (see "The lane start settings" in that decision).
An `Agent` spawn names no `model` and no `effort`: the spawn hook fills both from the role row or round row. A builder spawned above its row sets its model per spawn, under the owner's override. Its agent file pins the model of its row (decision `agent-model-cap`, "Every agent file pins").
Never rebase onto main after review. Only triage publishes the page.
Run `git fetch origin +refs/heads/roadmap:refs/remotes/origin/roadmap` before an Opus spawn and after a step grant.

## Task

{{title}}

Why: {{why}}
Source: {{source}}
Prior work: <#N (state)|branch|none found for words>
[lane] Push to: lane/{{slug}}
[agent] Push to: <coordinator names the branch, or none>
Fences: <coordinator names what not to change, by intent, with each exception>
For test or merge changes, read decisions `test-practices` and `merge-practices`.
For test or merge changes, locally an agent runs only the cases it adds or changes, a whole test file only when it is short, and `bin/cheap-lints --diff <base>`. Then it pushes; the draft PR's run covers the rest (decision `lanes-run-no-full-ci-job`).
When the Mac is busy or lags, an agent runs none of these locally: it pushes, opens or updates the draft PR and reads that run (owner, 2026-12-23 01:52 CST: when the Mac is busy, send lints to CI; ruling `own-offload-lint-to-ci-when-mac-busy`; the load-brake decision `machine-load-brake` backs it).
Do not run `git checkout <commit> -- <files>` (owner, 2026-12-13 14:09 CST, relayed).
[lane] A look question (how something looks) goes to the parent with a `designs` entry for each option (slug, label, file under `docs/design/page-item-<n>/`, and the pushed `commit` that holds it; `state`, `focus` and `drawn`, the drawn width, are optional), or one line on why an option has none. Triage sets `look: true` and asks for any missing file.
[plan] Write each premise as one line: `- P<n> [<kind>] <statement>. Source: <where>. Checked <date or never>.` (decision `premise-format`).

## Files

{{files}}

## Rulings

{{rulings}}

## Failure classes

Sort each failing test into class a-d (rule `outcomes-tests-are-statements`). Class d covers only a ruling quoted above.
Remold before add, red first (test-practices P12). A red test is re-pointed, never a reason to keep a worse outcome for the person the software serves.
A commit that adds lines to a test path carries a `Red-run:` trailer (decision `red-run-trailer-on-test-commits`). A `Red-run: none` commit on a non-document test path also carries `Case: extended <path>::<case>`; the check enforces that line.
Round 1 follows the store's round-1 review ruling. Round 3 is not automatic; that ruling says when.

## Done-check

{{check}}
[lane] The lane can run it.
[ci_only] A check marked `proved at batch CI` is proved only there; the lane does not fail on it.

First re-run on main the check behind each dated Finding or Checked claim in the step note. Stop and report a failed claim. Report each: "Checked <Mon D> on main <commit>: <result>".
Before you merge, run `~/.claude/bin/merge --lane-lint <pr>` (repos with `bin/ci-job`) and report its verdict; a red lane never merges. Run `merge --lane-lint` from the main checkout, never from a session or agent isolated in a worktree: Claude Code's worktree check can refuse it there. A cloud session runs no lane lint where CI can prove the head: it reports its PR's CI run instead.
When a PR changes a rule sentence or the decision record it cites, but not both, its body carries `Rules checked: <record> — no change` for each record, once the author has read the citing sentences and they still hold (decision `child-cites-not-copies`).
[lane] Mark the PR ready with `~/.claude/bin/merge <pr> --ready`, which runs the repo's ready checks. When it is ready, reviewed and green, run `~/.claude/bin/merge <pr> --confirm` at once. Add no check of your own.
[lane] A ready PR takes no push: return it to draft, push, then run `~/.claude/bin/merge <pr> --ready` (a cloud lane sends `--role lane --step <step>` in that call; decision `standing-merge-grant`).
[lane] After a rebase before review, push with `git push --force-with-lease=<branch>:<sha> origin HEAD:<branch>`, where `<sha>` is the tip you last pushed.
A coordinator-started lane merges its own PR (decision `session-tiers`, merge path). Where the merge tool refuses its confirm, a local session or the repo's coordinator, triage or consultant merges it. Decision `standing-merge-grant` names the repos where a cloud lane cannot merge.

## Report cap

[lane] Time: `~/.claude/bin/now-central`. Succinct, big rocks{{cap}}: Done, Deviations, Input Needed, Next, "Port to other repos: yes or no, and why". The owner never reads a lane: put each question and owner act (an override too), with its exact line, in your report, sent to your parent that turn; triage files it on the page under its step (`waiting-page`). Send the green head and branch to the coordinator.
[lane] A turn that a machine notice or a peer note began and that lands nothing gets one line (the one-line rule, `output-tracking-turn-one-line`), a ci-monitor event excepted. A reply with a word from `RELAY_BROKEN_RE`, or one that asks a question (an Input Needed item or a line ending in `?`), may run longer.
[agent] Time: `~/.claude/bin/now-central`. Succinct, big rocks{{cap}}: Done, Deviations, Input Needed, Next.

[lane] To pass a pull request to another session, do the steps under "To pass a pull request" in decision `lease` first, in order: they move its `pr-<N>` lease to the taker. Then send the mail.
End archive-ready (operating model, Lane bullet).

Agent spawn brief head

A spawn brief's first line holds a marker alone.
Markers: `Fix check` (the fix verifier row), `Round 2 of 3` and `Round 3 of 3` (a reviewer's round rows), and `Audit:`, all in `agent-model-cap`.

None for product code or docs.

An `Audit:` Explore names no `model`: the spawn hook fills the `Explore that audits or judges meaning` row of `agent-model-cap`.
An Agent spawn, a lane start and a lane brief need no `Prior work:` line: the guard adds the search hits to the text. A lane start or lane brief that gets no hits (decision `spawn-searches-existing-builds`) and a Workflow `agent()` call need the line (an `agent()` call of an exempt role needs none: Explore, reviewer, refuter, design-reviewer, claude-code-guide, web-fetch, record-writer; nor does a blind `agent()` call), backed by a `~/.claude/bin/item-search --prior-work <words from the spawn brief>` run in this session. A test-author's `none found` needs a 0-hit `~/.claude/bin/item-search --in <suite> <words>` run instead.
