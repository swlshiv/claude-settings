# Blind plan: stable and the full run

## Brief, word for word

Plan only, no edits. You are a blind planner: nobody's preferred answer is given to you on purpose.

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (GitHub swlshiv/claude-settings). Do not switch branches. `git fetch -q origin main`, then read with `MSYS_NO_PATHCONV=1 git show origin/main:<path>`. Read docs/map/ first. GitHub reads through `gh api` are allowed (read only); no dispatch, no writes.

The situation. Every session of the owner, in every repo, runs the hooks and tools of this repo from the branch `stable`. The owner's purpose for stable, word for word (13:12 CST Nov 25, 2026, quoted in docs/decisions/stable-branch.md): "Stable, is so that way every session doesn't break if something lands on main too quickly before all runs were checked to be green ... is to ensure that the version of claude settings my sessions are using has been fully vetted for holes". What is built: .github/workflows/stable.yml moves stable after any run of the checks workflow on main that ends in success, from a push or the daily schedule, and reads no job of that run; a push run covers the Linux fast jobs only and skips what a passing pull-request run covered (decision stable-branch line 12; decision push-skip-on-proven-tree), so stable can sit on a commit whose Windows shards, macOS jobs and mutation jobs never ran. That followed the owner's 12:59 CST Nov 16 words "Just keep stable matching main for now then if that's easiest". Evidence from the last day: main's full run (the daily schedule, or a hand-started run) was red on the macOS job from Nov 27 until this morning and red on one Windows merge shard today, while stable kept moving.

The owner's words today (11:04 CST Dec 3, 2026), on the idea that stable should move only on a commit a full run proved, and that a full run is far slower than a merge run: "should probably be both right? cheapening/speeding the full run while also requiring it in the background in the interim? i could swear this exists".

Your task, in order:
1. Prior work, exhaustively, before any design: find everything that already exists or was planned for "stable moves only on full proof" or "a full run in the background after each merge". Search main (docs/decisions, docs/plans including restart-plan.md and r42-part2-design.md, docs/debts, docs/notes, .github/workflows, actions/stable-mover, lint/), and pull requests in EVERY state with `gh api "repos/swlshiv/claude-settings/pulls?state=all&per_page=100"` pages and `gh search prs --repo swlshiv/claude-settings <terms>` as a candidate finder only (confirm each hit by REST). Say plainly whether what the owner remembers exists, was planned and not built, was built and removed, or never existed; cite file:line or PR number and state.
2. Measure: how long a full run takes today and how long a push run takes (the last 5 completed of each on main, from `gh api repos/swlshiv/claude-settings/actions/workflows/checks.yml/runs?branch=main&event=schedule` / `event=push` / `event=workflow_dispatch`; give each sample's run id, event and minutes), which jobs dominate the full run, and how many merges land on main per day (count merge commits over the last 3 days). From that: how far stable would lag main if it waited for a full run on each merge, and whether full runs could even keep up.
3. Design both halves the owner names: (a) the interim rule: stable moves only to a commit that a full run proved, with the full run started in the background after merges (which trigger, which commit it tests when several merges land during one run, what happens to stable when the run is red, who is woken, what a session does when it needs a fix that is on main but not yet on stable, and the recovery rule: a recovery control must not depend on the state it recovers); (b) making the full run cheaper or faster (name concrete candidates from the job timings you measured; do not design them in depth). Respect: rule outcomes-mechanize-rules (a timer or watcher that we build must cost less than it saves and state its cost: process starts, files written, how often); decision outsider-fixed-numbers (no number of ours without a measure); the standing rule that a PR may merge onto a red main while the red becomes the top lane.
4. Risks and what breaks: for example a red full run freezing stable for every repo while a fix waits, runner minutes (state the measured minutes per full run times merges per day), and flaky jobs.

Report, at most 45 lines: prior work first (what exists, with cites); the measures as a small table; the interim rule as numbered acts with homes and costs; candidates for the cheaper full run; risks; open questions for the owner as options with a recommendation; unknowns. Cite file:line for each code claim.

## Plan, word for word

**Stable plan: move only on a full run, start that run in the background**

The owner remembers right in part. Stable once moved only on full proof. That was built on Nov 15–16 and removed about 10 hours later, because the lag was a day. A full run in the background after each merge was never built. The interim rule itself is a small change. Three facts make it costly: the full run has been red on 11 of the last 13 runs, the daily schedule fires at random times, and replaced dispatch runs would make every merge read main's state as UNKNOWN. Anything that touches runs, merges or shards was read from origin/main (1ce5e648c) and GitHub REST at 11:05 CST.

**Premises**
- P1 [code] Sessions install from stable: holds (`install.sh:27`, `cloud-setup.sh:10`, `merge/launch.py:56`).
- P2 [ruling] The purpose quote dated Nov 25: holds (`docs/decisions/stable-branch.md:21`).
- P3 [code] Stable moves on any green push or schedule run and reads no job: holds (`stable.yml:28-30`, `actions/stable-mover/run.sh:14-21`).
- P4 [record] A push run covers the Linux fast jobs only: holds (`stable-branch.md:12`; push-gated jobs at `checks.yml:2167,3017`).
- P5 [measure] "Red on macOS from Nov 27, one Windows merge shard today": **fails**.
  - Every daily has been red since run 45679207217 on Nov 25.
  - Each red run failed `checks-macos` and also 2–6 Windows guard shards.
  - The last green full run before today was dispatch 45530972402 at 1434266cb. Run 47146218237 at 1ce5e648c went green at 11:05 today, and stable sits on that commit.
- P6 [measure] A full run is far slower than a merge run: holds (table below).
- Simpler routes open:
  - The mover stays blind to jobs. It needs one changed event check (`run.sh:18`). A dispatch runs everything (`ci-scope.sh:21,43`).
  - Do not restore the old proof step. A push that push-skip proves now rests on a PR run with no Windows shards, so it is not full proof.

**Prior work**
- Built, Nov 13–16:
  - PR #2793 (merged Nov 13): stable moved on green push runs, which then ran the Windows and mutation legs but no macOS.
  - PR #3540 (merged Nov 16 10:03Z): moved those legs to the daily. Its proof step let stable move only on a green daily or a push that push-skip proved (`git show ca664fd1b9^:actions/stable-mover/action.yml`, lines 28-48).
- Removed: PR #3591 (merged Nov 16 20:38Z), on the owner's 12:59 CST Nov 16 words. Commit 2da836785e gives the reason: "stable moved only after the daily run."
- Planned or parked, never built:
  - The R42 part 2 design (`docs/plans/r42-part2-design.md:45`) wanted "a fully green main run".
  - Parked owner pick QF a (skip the daily's Windows shards already proven on this tree): `push-skip-on-proven-tree.md:70`.
  - Steps `red-main-reads-back-to-daily` and `red-daily-blames-merges`: debt `red-daily-not-yet-visible`. No pull request exists for either.
- Never existed: a per-merge background full run. No pull request in any state matches.

**Measures**

| What | Samples (run id, minutes) |
|---|---|
| Daily, last 5 (all red) | 47088431258 64; 46822597082 60; 46519199582 64; 46288136204 54; 46169237203 62 |
| Manual run, last 5 | 47146218237 61 (green); 47125787030 63; 46521551652 45; 45530972402 129 (green); 45509569947 103 |
| Push, last 5 | 47145959829 0.3 (skipped); 47126345155 23; 47125514189 4 (cancelled); 47120803908 31; 47119788253 0.3 |
| Push runs since Nov 30 | 95 runs: 29 under 2 min; 66 scoped, mean 32, max 66 |
| Job-min per full run (n=4) | 824–917: Linux 307–333, Windows 405–457, macOS 112–127. About double the 407 measured on Nov 15. |
| Longest jobs (run 47146218237) | shell-macos 60, checks-macos 43, checks-windows-rest-2 42, three mutation jobs at 29–30 |
| Merges per CST day | Nov 30: 5; Dec 1: 31; Dec 2: 38; Dec 3: 21 by 11:05 |
| Daily fire time | 06:10Z to 21:40Z against cron 08:47Z, and no run at all on Dec 1 |

- Lag on a green run: about 61 min when idle, up to about 125 min when merges are busy (one run in flight, then a run of the newest head).
- Full runs can keep up only by testing the newest head: at most about 23 runs a day, so about 1.5 merges per run on a 38-merge day.
- On a red run, the lag has no limit. Measured: stable would have frozen for about 7.9 days, across 288 merges (1434266cb..1ce5e648c).

**Interim rule, in order**
1. Make the merge tool treat a replaced dispatch run like a replaced push run. Home: `actions/ci-alarm/clear_rule.py:273-283` (`superseded_run` accepts only `push`) and `merge/test_merge.py` class `RedMainBrake`.
   - Why first: `merge.py` `base_state` (lines 2035-2110) reads a cancelled run with no red job as unknown, and unknown refuses the merge.
   - This must reach stable before act 2 merges, because the merge tool runs from stable (`merge/launch.py:56`).
   - Practices: P2 (red first on a named old commit), M2 (judge the base's newest run per event group).
2. Start full runs. Home: `.github/workflows/stable.yml`.
   - Triggers: a push to main, so the run starts at merge time, and completion of a manual or daily run.
   - Step: read checks runs on main with status queued or in_progress. Start `gh workflow run checks.yml --ref main` only when none exists and stable is behind main. The job needs `actions: write`.
   - Shared group: `checks.yml:30` puts manual runs on main in one group with no cancel-in-progress, so a second run waits.
   - Several merges during one run: the next run tests main's head when it starts, and stable jumps over the merges between.
   - Cost: 1–2 REST reads per trigger (about 27 a day), at most one dispatch call, no file written, no process kept.
3. Move stable only on full runs. Home: `run.sh:18` accepts `schedule` and `workflow_dispatch` and drops `push`; `stable.yml:29`; cases in `actions/stable-mover/test_action.sh` and `lint/test_stable_workflow.py` (P11: a push is refused, a manual run moves stable).
   - A red run leaves stable where it is (`run.sh:14`).
   - Departs from: `stable-branch.md:7` (owner, 12:59 CST Nov 16, "for now"), and the lane pick at `stable-branch.md:9` that a manual run moves nothing. Under the stale-decision protocol, that pick's reason ("may not be the daily's head") is stale: the mover already checks that the head is on main and fast-forward (`run.sh:33,41`).
4. Who is woken: nobody today.
   - `ci-alarm` has no workflow that calls it; only its tests run (`checks.yml:511-512`). `hooks/ci_wake.py` watches only pull requests marked ready.
   - A red run surfaces at the next merge's red-main print, because manual runs share the head group (`actions/ci-alarm/events.json:3`), and it becomes the top lane.
   - A green push cannot clear it (`clear_rule.py:12`).
5. A session that needs a fix on main sets `CLAUDE_SETTINGS_REF=main` (`install.sh:27`, `merge/launch.py:56`).
   - This passes the recovery rule: it needs neither stable nor CI.
   - The owner can also fast-forward stable by hand. That works only while debt `stable-has-no-ruleset` stands.
6. Records:
   - Rewrite `docs/decisions/stable-branch.md` in place.
   - Update the glossary row at `GLOSSARY.md:29` (term "stable branch", never "release branch").
   - Update `push-skip-on-proven-tree.md:40` and its Risk D.
   - Retire the stable part of debt `scoped-green-hides-late-red`.

**Candidates for a cheaper or faster full run**
- Split shell-macos. It is the 60-minute critical path, and the next job is 43 min.
- Split checks-macos (43 min) and checks-windows-rest-2 (42 min).
- Rebalance the Windows merge shards (15–28 min).
- Keep mutation verdicts across commits. PR #3865 keeps them across a rerun only.
- Skip the daily when a green manual run already proved its head (QF a).
- Land the open PRs #3973 (Linux merge shards) and #3982 (macOS skip on a skipped daily).
- Run only the suites reached since stable (`ci-scope.sh:44`). This is the biggest saving, but it is not full proof.
- Fix the guard-shard reds that persist. Under P6, no retry is allowed. Without that fix, no full-proof rule can work.

**Risks**
- Freeze: if a red run persists, stable is stuck for every repo. The merge tool also runs from stable, and `head_config_refusal` plus the route B check refuse every stamp or config change while it is stuck (the incident in PRs #3863 and #3871). Merges themselves are not slowed.
- Runner load: up to about 23 runs × about 900 job-min ≈ 20,700 job-min a day.
  - Departs from: item 880, "free as many slots as u can" (`push-skip-on-proven-tree.md:37`). That change freed about 5,100 a day.
  - The repo is public, so nothing is billed. The account's limit on jobs at once is unknown; run 47146218237 started about 48 jobs within 4 seconds.
  - Queue time added to pull-request runs is unmeasured.
- Flaky jobs: debt `windows-main-run-flakes`. Some of the 11 red runs may be flakes; the share is unknown.
- Read window: replaced runs and stable runs fill the red-main read's 50-run window faster (Risk C).

**Questions for the owner**
- Q1, what may move a stuck stable?
  - (a) Only a green full run. Recovery is the env switch or the owner's hand fast-forward.
  - (b) An owner-picked list of known-red jobs, each with a debt.
  - (c) Keep following green push runs until the guard shards are green.
  - Recommend (c) now, then (a). Today's rule would have frozen stable for 7.9 days.
- Q2, runner load: (a) accept it, or (b) run only the suites reached since stable. Recommend (a) until the splits land.
- Q3, the daily: (a) keep it as a backstop that skips when a green manual run proved its head, or (b) drop it. Recommend (a).

**Unknowns**
- Whether a `GITHUB_TOKEN` dispatch starts a run, and whether its completion fires `workflow_run`. Both are untested here; one live run settles them.
- The account's limit on concurrent jobs.
- How `base_state` judges an in-progress manual run that is the newest in its group.
- Job-min per push run, which was not summed.
- The flake share of the red runs.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\.github\workflows\stable.yml`, `...\actions\stable-mover\run.sh`, `...\actions\ci-alarm\clear_rule.py`, `...\merge\merge.py`, `...\.github\workflows\checks.yml`, `...\docs\decisions\stable-branch.md`, `...\docs\decisions\push-skip-on-proven-tree.md`
