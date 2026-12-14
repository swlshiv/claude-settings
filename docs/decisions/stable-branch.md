# Stable moves on a green nightly full run of main

## The design

- owner, 2026-12-11 23:39 CST: the intention is that stable moves only on a green full run of main. That is not how it works yet.
- owner, 2026-12-12 15:38 CST: today any green run on main moves stable. That gap is his to patch himself, and the patch makes the nightly run pass before stable moves (feedback item fb-1538-1).
- owner, 2026-12-14 01:18 CST: the plan is a nightly full run of main that stable takes. If that run goes red, fixing it comes first. Main's own runs cover what a change touches, plus some mandatory suites that the CI session knows.

Under the design, stable moves only to the head of a green nightly full run. A red nightly leaves it where it is. A push run does not move it. The nightly is the daily schedule run.

## Today's behaviour

Today differs from the design on two counts. Both are gaps being fixed, not the ruling.

- Any green run on main moves stable: a push run or a schedule run. The move job reads both (`.github/workflows/stable.yml`, job `move`).
- Every merge queue run is a full run. `pr_full` in `.github/scripts/ci-scope.sh` is true on a `merge_group` event.

owner, 2026-12-12 23:21 CST: a nightly run skips its heavy jobs when a full merge queue run proved its head. Stable still moves on that run (`.github/workflows/stable.yml` comment; the `queue_proven` check in the nightly-skip script).

Sessions and installers run from a branch named `stable` on origin. Restart plan entry R42 part 2 (the stable branch design) sets this. The owner approved that design 2026-11-12 09:48 CST, relayed by the coordinator at 09:50 CST.

owner, 2026-11-16 12:59 CST: for now, stable matches main, so each green push run of main moves it. That rule is in force until the gap closes.

How the move works now:

- Trigger: `workflow_run` on the checks workflow's completion, for a run on main that ends in success. Two events count: `push` and `schedule` (the daily). A manual (`workflow_dispatch`) run moves nothing, since a manual run may not be the daily's head. Home of the move: `actions/stable-mover/run.sh`.
- Move: fast-forward `stable` to that run's head sha. A move that is not a fast-forward is refused. The job never force-pushes.
- A red, cancelled or unknown run leaves `stable` where it is.
- A green push run covers the Linux fast jobs only (decision `push-skip-on-proven-tree`, which lets a push skip checks a passing PR run covered). So `stable` can sit on a commit whose Windows and mutation jobs have not run. The next daily covers them. The owner accepted this until the second half of ruling 70a lands (section "Owner ruling 70a").
- Installers and the merge tool read `stable`. Their fallback is decision `stable-fallback-warn`: they fall back to main when stable is missing.

Alternative not taken: a last job in the checks workflow, on push to main, in place of a separate workflow file. Refuter, 2026-11-11 22:58 CST, simpler route. The design names the `workflow_run` trigger.

## Owner ruling: route B, stay on stable with a PR check

Owner ruling fb-1427-1, 14:27 CST Nov 25 2026, in the consultant's chat, on option "(b) Stay on stable + a PR check": "this is approved." This is route B.

The owner's purpose, 13:12 CST Nov 25: "Stable, is so that way every session doesn't break if something lands on main too quickly before all runs were checked to be green ... is to ensure that the version of claude settings my sessions are using has been fully vetted for holes".

The owner, 13:25 CST Nov 25: "I think I approved it though, as long as it accomplishes what I actually set out to have" and "however that's accomplished, yes it's up to you so feel free".

Route B, widened 13:58 CST Nov 25 by the Sim Manager under the owner's 13:25 grant. This is the Sim Manager's decision, not an owner quote.

- The merge tool keeps running from `stable`. The recovery switch `CLAUDE_SETTINGS_REF=main` stays. It makes installers read main, not `stable`.
- The PR check runs stable's readers on each pull request's tree. It covers every main file the installed copy reads: `.github/stamp.json`, `.github/workflows`, the records page while the tree tracks it, and the parsed config. Job `checks` runs it in two steps: a fixture suite for the check, and the check itself, `lint/check_stable_readers.py`. It fails when a stable reader refuses the tree, or reads it differently from the PR's own reader. It judges the committed records page (`page_is_generated`) only when the tree tracks it and the PR changed that page. Claude-settings tracks no records page (ruling 111c, the generated pages leave main, Dec 4, 2026), so that judgment never runs there.
- A PR that changes no data file gets each difference waived, with one printed line per key. The data files are `.github/stamp.json`, `.github/workflows` and the records page, compared with the base ref. A PR that deletes the records page changes it (`git diff --name-only` lists a deletion), so the change that removes the page waives no difference. A later PR on a base with no page leaves it unchanged (`probe` in `lint/check_stable_readers.py`). If the PR changes any one of them, no difference is waived. A refusal is never waived.
- A PR head config value the stable tool cannot read is refused: `head_config_refusal` in `merge/merge.py`, under decision `config-lands-after-its-reader`. It runs in the lane lint, the ready path and confirm, before any claim or push. It does not run under `--fast-checks`.
- One reader for the guard and the tool. This replaces the split at `hooks/guard_merge.py` lines 195-215.
- Cost accepted: format changes wait for stable. Lag shortens through CI cuts and runner capacity.

Dropped options:

- Move at merge: `stable` moves at each merge, on a proven tree. Only 6 of 80 merges qualify.
- Tolerant readers: readers that accept values they do not know. Unsafe for most keys.

74 of 80 merged trees were untested.

Why: stable keeps sessions off changes that are not vetted. Stable moves on a push or daily run that ends with success, by fast-forward only, and reads no job of the run. A red run never moves it. A green run that skipped a suite does (see the green push run bullet above). Restart plan entry R42 part 2.

Incident: PR #3863 (branch `confirm-needs-proof`) and PR #3871 (branch `lint-runs-listed-suites`) each put a stamp value on main together with its reader. Stable refused main's stamp until stable moved. Debt `old-merge-tool-refuses-stamp`: an old merge tool refuses main's `stamp.json`. <!-- glossary-ok: the debt's real id, as docs/records.md lists it -->

Cost per PR run, as measured: 2.8 s, or 7.8 s with the page proof (n=1 each). At most six python starts: four without the page proof (this script, a probe of each tree's readers, and the stable records generator), and two more with it, one in each probe.

## Owner ruling 70a: make the full run green and faster first, then switch stable to full runs

Owner, 11:46 CST Dec 3, 2026, ruling 70a, in reply to the option "70a (my pick, and both agents' order): first make the full run stay green and get faster: fix the guard shards that stay red, split the three slowest jobs. Stable keeps following push runs until then. Then switch stable to full runs only. Gain: you get both halves you asked for, and stable never freezes. Lose: stable stays partly vetted until the fixes land.": "approved".

- First half: fix the guard shards that stay red, and split the three slowest full-run jobs for wall time. Lane `win-rest-split` takes the Windows part: it splits `checks-windows-rest-2` into `checks-windows-rest-2` and `checks-windows-rest-3`. It touches no macOS job.
- Stable keeps following each green push run, as the sections above say, until the second half lands. The ruling orders that switch once the first half is done. `stable.yml` and `actions/stable-mover` are untouched until the second half.
- Second half: switch stable to full runs only. Not built yet. The design above names the nightly full run as the run stable takes (owner, 2026-12-14 01:18 CST).

Owner, 13:05 CST Dec 3, 2026, on how the full run starts: "id say for now still just the overnight run" and "i have plans for expanding but ask me them later". The full run stays the daily schedule. No per-merge starter is added, and the schedule triggers in `checks.yml` do not change.

## The guard

The merge guard (`hooks/guard_merge.py`) checks the stamp's `merge.requiredChecks` string against the pinned strings of the installed merge tool. A string that tool does not pin is an unknown pin. The merge check refuses the head as unknown and names the string. Its remedy offers waiting for a tool that pins the string, or landing that string's reader. A push to a ready pull request under an unknown pin is judged as under the protection pin, and the guard prints one warn line on stderr that names the string. On a ready mark whose page read is unknown, the refusal names the followed ref (`stale_install.followed_ref`, `origin/stable` by default) when the installed copy is behind it.

Single reader: open. Route B makes the guard and the tool share one reader (see route B). Until then the guard loads the pinned copy's reader, `merge/merge.py` beside the hook's real path. The tool runs the followed ref's tree: `merge/launch.py` checks out `origin/stable` in a temporary worktree. So the guard's pin list can differ from the tool's when the installed copy and the followed ref differ.

Kind: process
Home: docs/plans/restart-plan.md
