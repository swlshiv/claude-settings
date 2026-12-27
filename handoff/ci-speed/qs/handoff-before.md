# Handoff: CI speed lane (cloud), second session

## Rulings with NO HOME YET

- fb-1520-1, owner, 15:20 CST Dec 24, 2026: "no my stance on privacy is relatively okay when it comes to these sort of things only thing that should be private is obvious stuff like secrets/token keys etc, names/etc are totally okay". Home: docs/decisions/public-paths-no-scrub.md. The lane privacy-stance-check writes it (its brief makes it the only writer). Until that lane starts, it is on no branch.

## Waiting on the owner in this session

none

## Goal

Cut CI and merge queue waiting time in claude-settings and drop no test that can catch a break. The owner, 12:12 CST Dec 24, 2026: "Continue the CI speed lane in swlshiv/claude-settings." The earlier handoff is on branch lane/queue-speed-handoff, handoff/queue-speed/HANDOFF.md (the owner: "That branch is for reading only: never merge it."). Each improvement also goes into skill ci-hygiene (docs/decisions/shared-savings-mandate.md).

The work now, the owner's words of Dec 24, 2026:
- 15:16 CST: "using ultracode can you ensure a full deep review workflow of the ci-hygiene skill vs the best practices we implement / code ensuring they're perfectly aligned?"
- 15:18 CST: "also ensure it perfeclty explains merge queue vs no merge queue, draft ci, ready ci, merge ci, after merge, local tests/linting, and ideally evne more nuances that our child repos may have ie swift compiles/xcode only tests (mac runner items), screeenshots, browsers, preload/packages (npm, playwright, etc)  and/or let me know if ci hygiene also does (or even should) talk about containerization (say docker file types) etc"
- 15:19 CST: "I'd say focus on q_max, ios-adblock, degen, banchi, mailaudit, and home."
- 15:21 CST, on public-paths-no-scrub: "can you spawn another cloud sesison this to ensure this is somehow mechanizable i raelly dislike being told a wrong stance on this thing it causes unwanted issues for me"
- 15:23 CST: "and Note once the skill is fixed/finished btw you may actually start implementing those fixes in the aforementoined child repos (maybe a cloud session for each of them will be better suited)"

## Working premises

- P1 [ruling] fb-1212-1 (standing, process only). The owner, 12:12 CST Dec 24, 2026: "I approve you working on the branches named here. Work as the handoff says: draft PR, CI, a fresh agent's review recorded with the merge tool, ready, then merge on green." Source: docs/decisions/session-tiers.md (how a lane lands its work). Checked 2026-12-24.
- P2 [ruling] The owner's work order, 12:12 CST Dec 24, 2026: 5704, 5705, then "the Linux half", then "five full queue runs to measure the result, the early-exit trial for red PRs, and the small items in the handoff". Left: the early-exit trial, and the small items under Next steps. Source: docs/decisions/session-tiers.md. Checked 2026-12-24.
- P3 [measured] Longest job of full queue runs: with #5705 only, five runs, average 13.4 min; with #5721 too, eight runs (51655929340 to 51659642038), average 13.5, 11.7 to 15.0. The planner's model said 12.9, and its own check line was 13.8; no owner limit exists (docs/decisions/ci-speed-no-time-targets.md). Dec 23, before any cut: middle 20.1. Source: scratchpad full.py. Checked 2026-12-24.
- P4 [measured] The Windows janitor sweep leads 4 of those 8 runs. A third sweep shard gains about 0.5 min and costs one more job. Lane pick: stop cutting jobs. Source: full.py. Checked 2026-12-24.
- P5 [measured] Last 50 red queue runs up to 13:32 CST Dec 24: a guard mutation test job was red in 10, first in 6. Source: firstred.py. Checked 2026-12-24.
- P6 [measured] The merge tool acts only for the step recorded last: before each `--confirm`, stand on that lane's branch, run `merge --role lane --step <slug>` in its own background call, and wait for its end. Source: its refusal merge-confirm-repo. Checked 2026-12-24.
- P7 [measured] What the CI of the child repos uses (grep of their workflows): degen builds and pushes Docker images for two architectures, plus xcodebuild and Playwright; q_max uses `services:`, a Dockerfile and a devcontainer; banchi one job `container:` and a macOS job; mailaudit and home use runner label xcode-27; ios-adblock macos-26; home holds two add-on Dockerfiles. SKILL.md holds one line on containers (line 33). Source: scratchpad clones.sh output. Checked 2026-12-24.

## Where things stand

- Merged on Dec 24 with after-merge steps done: #5704, #5705, #5721. #5704's macOS cases pass under both bash versions.
- #5742, draft, branch lane/queue-speed-lessons, head 557ca3d5ec: two lessons for ci-hygiene step 15 and the measured shard times in ci-job-caps. Markdown only, no review owed. Wording checks passed here.
- lane:privacy-stance-check is NOT started. Brief: scratchpad brief-privacy.md. `bin/lane-start privacy-stance-check "privacy stance" "<Grant line>" <brief> --transcript <transcript>` prints the create_session fields once its rules pass. Still open: rule lane-one-topic refuses the topic; rule lane-step-dup wants a list_sessions read. Pages 1 and 2 (100 rows each, newest first, back to Nov 28) show no live session on this job.
- The owner was told: on containers, the lean is a short test plus pin and cache rules, not a general Docker guide. He was also told that each child repo gets a cloud session with only the confirmed fixes that fit it.

## Work in flight

- Workflow wf_a52d666a-ca6 (task w69ih82k4): nine readers check skill ci-hygiene against our code and decisions both ways, each batch with a skeptic, then a critic. It reads the checkout on branch lane/queue-speed-lessons, so do not switch that branch or edit those files until it ends.
- Workflow wf_fd8e95fd-6e2 (task wvu9ocv7t): the life of a pull request, the six child repos, GitHub docs, then one merged list with skeptics. Same checkout. Script: the session's workflows/scripts folder, ci-hygiene-coverage-review-wf_38f3c54a-408.js.
- step:queue-early-red, the early-exit trial on eight Linux guard mutation jobs: no result yet. It needs a red one in the front entry. Check-in trig_014uvE8SuyS2GWTgDsWB25LC at 08:20 CST Dec 25 reads it.
- Check-in trig_01MPr77EbrxrxZ2L1MbsurC5 at 15:31 CST: ready and merge #5742.
- Mail watcher: `mail wait` in the background (b7px2xefj) since 14:11 CST, its one restart. Triage since 15:51 CST: repo/swlshiv-claude-settings (cloud session_01MVD32Q2uwer74RiXSS4a5Y).
- Servers: none.

## Next steps

1. Start lane privacy-stance-check, then give the owner its link.
2. #5742: on a green draft run, `merge --role lane --step queue-speed-lessons 5742 --ready`, then merge on the ready run's green, then the after-merge steps.
3. When both workflows end: read their results, check the high findings yourself, then make one pull request with the confirmed skill fixes, the life cycle and child repo text, and the container section. A fresh reviewer reads it. A fix that would change a ruling goes to the owner first. Tell the owner what was found, dropped and left unknown.
4. Once that skill pull request has merged: one cloud session each for q_max, ios-adblock, degen, banchi, mailaudit and home, which puts the confirmed fixes that fit that repo in (the owner's 15:23 CST ask). Each brief also holds that repo's own bugs that the review found.
5. Read the early-red trial (red.py). It works when the posted row has app id 15368 and `removed_from_merge_queue` comes before the run's other jobs end, and the run ends as failure. Then widen it; the earlier handoff lists the edits. The same pull request must put P3 and P4 into docs/decisions/ci-job-caps.md (the eight-run average and the sweep finding).
6. Small items, in the pull request of step 5 or as notes: reviewer nit F1, checks.yml:3479, the family step is skipped when an earlier shoot suite fails, so a shoot flake hides shard 2's result; reviewer nit F3, test_windows_split.py:1648, any `uses:` step counts as setup.
7. Tell triage that the waiting page is behind main's page.html (item 10 of the earlier handoff), if it still is.
8. Remove this lane's checkouts at the end, the nested one too, and the empty scratchpad file dump_never.

## Files and commands

- Scratchpad /tmp/claude-0/s/536499221305/scratchpad/qs: brief-privacy.md, full.py `<run>...`, times.py, steps.py, red.py `<run> <pr>`, reds.py `<run>...`, firstred.py, clones.sh, body13.md (the text of #5742).
- Child clones, read-only: /home/user/swlshiv/banchi, /home/user/swlshiv/mailaudit, /home/user/home, /home/user/ios-adblock, /home/user/degen, /home/user/q_max (also joyous and frag-head-beta, out of focus).
- Checkouts: .claude/worktrees/sim-case-72, .claude/worktrees/windows-stamp, the nested .claude/worktrees/windows-stamp/.claude/worktrees/fixtureless (this session stands here, on lane/queue-speed-lessons), and .claude/worktrees/agent-accb44a86d4a67713.
- While an agent or background command runs, a long foreground call is refused: write a script file first, or run the command in the background.
- A pull request text needs the line `Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc`. Rules lines: `python3 lint/compliance_probes.py lines . --base origin/main`.
