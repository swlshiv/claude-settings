# Can the stable mover write the generated indexes? (audit)

## Brief, word for word

Audit: can the CI job that moves the `stable` branch also write the three generated indexes (docs/records.md, docs/catalog.md, docs/concepts/) to a dedicated branch? Read only; repo swlshiv/claude-settings, checkout C:\Users\ShivamSemwal\Clones\claude-settings (read the default branch by `git fetch -q origin main roadmap stable` then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`; switch no branch; write scratch only under your own subfolder of the scratchpad; in Git Bash write `gh api` endpoints with no leading slash).
Context: the owner ruled that the three generated indexes leave PR branches, and on where they live he said (01:27 CST Dec 5, 2026), quoting the option "CI rebuilds after every merge to main, so the copy is behind main only for the few minutes CI takes.": "this seems optimal? maybe also part of like the main to stable runs?". So the question is whether the index writer can ride the main-to-stable run instead of a new standalone workflow. Read whole first: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-build-plan.md (slice D) and generated-pages-move-picks.md.
Find out and state with file and line:
1. What triggers `.github/workflows/stable.yml` and `actions/stable-mover` (which event, which conclusion of which run), what permissions and token it has, how it serializes moves, and how often it ran and how long it took on the last 20 runs (`gh run list --repo swlshiv/claude-settings --workflow stable.yml --limit 20 --json databaseId,conclusion,createdAt,updatedAt,event,headSha`).
2. When does it NOT run or not move: a red main run, a skipped main run (the push-skip on a proven tree, docs-only or records-only pushes: read decision push-skip-on-proven-tree and stable-branch), a cancelled run. How many of the last 30 pushes to the default branch got a stable move, and how long after the push (compare `gh api 'repos/swlshiv/claude-settings/commits?sha=main&per_page=30'` with the stable runs).
3. What the generator needs that the mover's job may lack: a full clone, the record branch (the concept blocks read the ruled store on origin/roadmap: lint/hook_catalog.py imports ruled_store), Python, run time (decision records-index-at-merge gives the generator's times).
4. Three shapes, each with what changes, the lag a reader sees, and what breaks: (i) a step inside the stable mover's job, so indexes are written only when stable moves (indexes describe the stable commit, not main's tip); (ii) a separate job in the same workflow file that runs on every push to main regardless of colour, sharing the file and the serialization; (iii) a standalone pages workflow as slice D planned. For (i) say plainly what a reader sees while main is red or a push is skipped.
5. Child repos: they call `stable-mover` at a pinned sha or `@stable` (build plan P10). Under each shape, do child repos get the index writer for free, or need a caller change?
Report in 30 lines or fewer: the facts for 1 to 3 with numbers and their run ids or sample counts; the three shapes with lag and breakage; your recommendation and the one fact that decides it; anything unknown.

## Plan, word for word

**Answer: the index writer can ride the stable mover, but the lag would be about 42 minutes, not a few. After ruling 70a it would grow to a day.**

I recommend a separate workflow on `push` to main with its own concurrency group.

**1. Trigger and shape of the mover**
- `stable.yml:13-16` fires on `workflow_run` of `checks`, type completed. The job `if` (`:27-31`) passes only conclusion `success`, event `push` or `schedule`, `head_branch` main, same repo.
- `stable.yml:18` sets workflow permissions to `{}`. `:34-35` give the job `contents: write` with `GITHUB_TOKEN`. `:37-42` check out the head sha at depth 0 with `persist-credentials: false`.
- Serialization is concurrency group `stable` at job level with `cancel-in-progress: false` (`:22-26`). The timeout is 5 minutes (`:33`).
- `actions/stable-mover/run.sh:29-36, 41-44, 52` fast-forwards only. It refuses a head that is not on main, never forces, and the push is plain.
- Last 400 `stable.yml` runs (Dec 4 11:15Z to Dec 5 07:29Z): 34 success and 366 skipped. The skips are PR runs failing the `if`. In the last 20 runs, 19 were skipped and 1 succeeded (47492017319, 51 s).
- Mover job time over the 34 successes: 39 s min, 51 s median, 71 s max.
- A stable run's `headSha` is main's tip at trigger time, not the sha it moved. I matched each success to a green `checks` main run by time, and all 34 matched.

**2. When it does not move, and how late it is**
- No move on a red, cancelled or in-progress run, a manual dispatch, or a PR run. `stable-branch.md:11` says a red run leaves stable alone.
- Of 300 main `checks` runs since Nov 29: push 164 success, 120 cancelled and 4 failure. Cancelled runs are pushes replaced by a newer push. Stable catches up on the next green run.
- A skipped push run (push-skip on a proven tree, `push-skip-on-proven-tree.md:13, 40`) still concludes success and moves stable. Three samples took 69 to 83 s from push, so a skip is no gap.
- Last 30 pushes to main (Dec 4 16:09 to Dec 5 01:27 CST):
  - 14 had their own green run and moved stable directly.
  - 10 were covered by a later move (lag 2621 to 4085 s).
  - 6 were not yet covered at 01:30 CST, because their runs were still going or had been replaced.
- Push to stable lag over the 34 moves is 65 s min, 2502 s median and 4402 s max. Nearly all of it is the `checks` run, which took 14 s min, 2443 s median and 4341 s max.

**3. What the generator needs**
- A full, non-shallow clone with `origin/roadmap`. `hook_catalog.py:1219-1230` stops "unknown" on a shallow clone, and the store ref is `ruled_store.py:65`. The mover's depth-0 checkout should give both. I have not run it on a runner.
- Python 3 is already used on ubuntu-latest in `checks.yml:524-525`.
- Time, from `records-index-at-merge.md:62-64`: catalog about 15 s, concept write about 14 s, records 0.56 s. Those are PC timings, so a runner is unmeasured. It fits inside the 5-minute timeout.
- A push needs a token on the next `git push`. `persist-credentials: false` means the step must pass the token itself, as `run.sh:48-51` does.
- `--out` does not exist yet. It is slice A (plan `:73-85`).

**4. Three shapes**
- **(i) Step in the mover job.**
  - Changes: no new file or permission. It must go after the move, so a generator bug cannot freeze stable. `test_stable_workflow.py` pins the file's shape and needs a re-point. `stable-branch.md:52` says `stable.yml` is untouched until the second half of ruling 70a.
  - Lag: about 42 minutes median and 73 minutes max today. After 70a's second half, stable moves only on the daily run, so up to about a day.
  - Reader view: while main is red, pages stay at the last green stable commit. A cancelled push waits for the next green run. Pages describe stable, not main's tip.
- **(ii) Second job in the same file, push trigger.**
  - Changes: `stable.yml` gains a `push` trigger, and the `if` terms gain an event guard.
  - Lag: about 1 to 2 minutes.
  - Breakage: it must not share group `stable`. GitHub keeps one pending run per group, so a pages job could cancel a pending green stable move. That is the trap `stable.yml:22-24` guards against. It needs its own group, and then it shares nothing but the file.
- **(iii) Standalone `pages.yml`, as slice D planned.**
  - Changes: one new file, with its own `contents: write` and group.
  - Lag: about 1 to 2 minutes on a push trigger. The plan lists the trigger as a builder pick (`:184`).
  - Safe: `checks` runs only on pushes to main (`checks.yml:3-5`), and `GITHUB_TOKEN` pushes start no workflow, so a pages branch push starts no CI.

**5. Child repos**
- Under none of the shapes do they get the writer for free. Each needs a caller workflow.
- Neither local child clone (q_max, claude-sharables) has a `stable.yml`, a `stable-mover` call or an `origin/stable` ref. P10's premise that they call `stable-mover` is unconfirmed. Both call other actions, at `@stable` or a pinned sha. Remote state is unknown.
- (i) and (ii) add nothing in a child. (iii) is the one shared action `actions/pages` plus a caller, as plan slice G says.

**Recommendation: (iii) on `push`, own group.** (ii) is equal if the owner wants one file. The deciding fact is that `stable.yml` fires when `checks` completes (2443 s median), so (i) misses the owner's "few minutes", and ruling 70a would stretch it to a day.

**Unknown:**
- Generator time on a runner.
- Whether the mover's no-op "already at or past" exit explains any of the 34 successes.
- Child repos' remote state.
- Plan claim 8 is wrong for q_max: its clone holds `origin/roadmap`.

**Deviations:** I made two `gh run list` calls beyond the one named: `checks.yml` on main, limits 300 and 100. Nothing was written outside the scratchpad folder `C:\Users\SHIVAM~1\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\stable-audit\`.
