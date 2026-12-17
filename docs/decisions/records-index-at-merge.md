# One records index page, rebuilt by the merge tool before ready

## Ruling

Each repo that keeps records has one generated index page, `docs/records.md`. It lists each decision and
debt with a one-line gist. Only the generator rebuilds the page: the merge tool runs it before ready, and CI runs it after each push to main and writes the page to the branch `pages` (owner, 15:13 CST Dec 12, 2026). A branch never edits the page by hand.

Claude-settings lists the page in `.gitignore`, so the page is not tracked there (ruling 111c, the generated pages leave main, Dec 4, 2026). The tool still runs the generator in its worktree, but `git add -A` never stages the page, so the tree hash does not change: no records commit and no records push happens. The catalog generator does not run either, because the catalog is untracked too (`tracked_pages`). `ready_page_state` then reads current. The rules in this record about a stale page (the commit, push, heal, repair, refusal and clash checks) cover a repo that tracks its page. The concept pages are rebuilt and committed in every repo.

A lane that edited a page the base then removed meets a modify/delete conflict on its next merge of main. The settle is `git rm <page>`, for `docs/records.md` and `docs/catalog.md` alike. The guard `records-page` refuses the commit that finishes that merge while it keeps either page, when the base's `.gitignore` lists the page and the base holds none (`_merge_keeps_ignored_page`); its read of the base's `.gitignore` refuses when it cannot be answered, and a base with no `.gitignore` is no hit. A plain commit on a lane that only inherited the page is no hit. On a ready `--confirm` the merge tool settles a conflict on those pages alone itself: one merge commit that removes them (`drop_pages`), no page commit. That commit is no clean merge of the base, so `proven_head` does not carry a run over it: the run stops after the push and a later confirm reads the pushed head's own run. The draft step and `merge --ready` merge main into no head, so their conflict stop names `git rm`. `lint/hook_catalog.py --check` is red for a tree that tracks a page its own `.gitignore` lists (`page_tracked_though_listed`), which backstops `git merge --continue`, a forced add and a revert that restores a page. Review-round fixes by the orchestrator's pick, not owner rulings.

The generated index leaves pull request branches (owner rulings 111c and 108a, and his ruling of Dec 12). The generated index is three pages: `docs/records.md`, `docs/catalog.md` and the generated block of each page in `docs/concepts/`. Owner 111c, about 23:16 CST Dec 4, 2026: move all three pages off pull request branches now (about 110 files), so that no page ever clashes, at the price of the largest build, which reaches child repos; the Windows session lands it, not this session. Owner 108a, 01:27 CST Dec 5, 2026: CI rebuilds after every merge to main, so the copy is behind main only for the few minutes CI takes; he asked whether the main-to-stable run could carry the build. Owner, 15:13 CST Dec 12, 2026: after each push to main, CI rebuilds the generated index on a branch of its own, no pull request carries it and no extra pull request is needed; land it now. The name "generated index" is the owner's, relayed by the coordinator (line 147 of the Sim Manager's open-work list); `GLOSSARY.md` holds the row.
The picks inside those rulings are not the owner's words. The Sim Manager's pick 110a: the job is its own small workflow (`.github/workflows/pages.yml`) with its own concurrency group, started by each push to main and run beside the checks run. The owner's 108a ruling named the main-to-stable run. The Sim Manager's measure for question 110 (34 stable moves, Dec 4 to Dec 5; not measured again here) put that run 65 s to 73 min behind a push to main, 42 min at the median, so the generated index would wait for it. The Sim Manager's pick after the refuter: the branch is an orphan, and each link of the records page is absolute to main, because a relative link ends in a page the branch does not hold. The coordinator's picks of Dec 12: one concurrency group is one writer, so the script has no retry loop; the job checks out main's tip, so a re-run never writes an older generated index; the script lives in this repo and no action calls it yet, and holds no name of this repo; the concept pages are a later slice (E2).
Built: the generator's `--out DIR`, with `--link-base URL` and `--built-from SHA` (`lint/hook_catalog.py`: the records page and the catalog under DIR, each link absolute, each page naming `Built from commit <sha>` under its title); the script `.github/scripts/pages.py`, which commits only those pages onto the orphan branch `pages` (parent: the branch's tip; message line `Pages-source: <sha>`), never pushes with force, and writes no other branch; the workflow `.github/workflows/pages.yml` (push to main only; checkout of main's tip; one group, `cancel-in-progress` false; `contents: write` in this job only); the `keepBranches` and `ignoreChecks` entries of `.github/stamp.json`. A run whose pages equal the tip's makes no commit; the pages name their commit, so each new commit on main makes one commit on `pages`, and only a re-run of one commit changes nothing. The commit's tree is the generator's output alone, so a page the generator no longer writes leaves the branch in the same commit. A relative link in a record's gist resolves against that record's own folder and is made absolute like the row links (`absolute_links` in `lint/hook_catalog.py`); the catalog holds no link. A push the origin rejects is a red run, and the next run builds on the new tip. The script's UNKNOWN (exit 2) covers a missing `LINK_BASE`, a generator that exits 2, and a generator that writes no page while the `pages` branch stands: an empty output is more likely a fault than a fact, so it never reads as "nothing to publish". A generator that exits 1 or a failed push prints `pages: failed:` and exits 1. The token goes to the push alone: the reads of origin and the generator run without it, and the fetch takes the tip only (`--depth 1`). A call to origin that gets no byte for 600 s (`HANG_SECONDS_DEFAULT`, `hooks/_nowindow.py`) ends by git's own silence stop, the hang rule of decision `hang-stop`; no wall-clock cap is set, and the job's own limit bounds the run.
Not built yet: the concept pages. Main keeps its tracked `docs/concepts/`, and the ready pass still rebuilds and commits it (below). Main tracks neither `docs/records.md` nor `docs/catalog.md`; only the `pages` branch holds them. The page-only rules, the `records-page` guards and the stale-page repair stand until what is still owed: the cutover slice (E1 for the records page and the catalog, E2 for the concept pages) and the delete slice (F). No code reads a page from the branch: its writer fetches only the branch tip, as a commit parent. Three texts send a reader to it by hand, each with `git show origin/pages:<page>`: the README row for `docs/`, the reviewer agent's round-1 ruling check, and the hooks map page. The concept pages are not on it: `--out` writes no concept page, because `--concepts` has no `--out` form and the ruled store belongs to the concept write. No child repo calls the job.
Readers of the generated index job. Each page says which commit it was built from (`Built from commit <sha>`, and the commit's `Pages-source` line). No existing reader reads a red `pages` run, or says when the branch is behind main. The three texts named above already point readers at the branch by hand, ahead of E1. The reader switch is slice E1, which must name the reader that says "behind main" before it moves any reader (open with the owner). A reader of the branch while it is behind compares the commit each page names with main's tip by hand; nothing warns. The three texts named above now carry that check: each compares the page's line 3 with `git rev-parse origin/main` and prefers a local build where they differ. E1's automatic behind-main reader stays open with the owner. The merge tool's red-main and head readers leave the `pages` run out through `merge.ignoreChecks` (`.github/stamp.json`, name `pages`), by the run's name. So no second workflow may take the name `pages`, or its failed runs would read green: the check "Stable readers accept this tree" (`lint/check_stable_readers.py`, reader `ignore_clashes` of the merge tool) refuses a tree where two workflow files share an ignored run name. `merge --main-run` and the merge watch of `hooks/ci_wake.py` both call `main_run_judged` (in the merge tool), with the ignore list from `main_run_ignored`, which reads `merge.ignoreChecks` from the merge config on origin's main; the merge watch reads it once, before its wait, and its wait skips a run of an ignored name, so a hung `pages` run holds no wake. A merge config that cannot be read gives an unknown line, never a verdict. The main-run read takes 100 runs of each judged event (`MAIN_RUNS_READ`, the most a page gives), since the `pages` run adds one run to each push: a red run stays in the window for at least as many pushes as before (33 at three runs a push, against 25 at two with 50). Tests pin the first caller (`MainRunCallerIgnores` in the merge tool's test file) and the merge watch's ignore list (`hooks/test_ci_wake.py`).
Cost (the generated index job, one run per push to main; read from the code): one runner job per push to main, with one `git ls-remote`, at most one `git fetch --depth 1` of the `pages` branch and at most one `git push` of that branch. The run time on a runner is unmeasured. The generator and the script together took 1.4 s on a shallow clone of this repo on the PC (n=1, quiet machine, a local origin), unmeasured on a runner. The branch gains one commit per push to main, unmeasured in size. `lint/test_pages_script.py` pins the script (step "Pages script fixture suite" of `checks.yml`); no test runs the workflow itself. `main_run_ignored` adds one `git fetch` of main and one read of the merge config to each `--main-run` read and, once, to each merge watch (not to each read of its verdict; unmeasured). The check "Stable readers accept this tree" adds a reader call (a line scan of the workflow files) to its existing run.

Until the cutover (decision `all-repos-switch-together`), the tool rebuilds the page on the integration branch before the branch goes ready. After it, the tool rebuilds the page on each lane branch before that PR merges. `merge <pr> --confirm`
on a draft PR is that step (`draft_step`), and it never merges main. On the default base, it refuses a head that
conflicts with the base or cannot be read (`holds_base`), and a head whose last commit carries a Record-claim (`head_claim`). It commits the page
alone (the generated pages, one commit; see the paragraph "The ready pass rebuilds three generated pages" below), pushes it, and stops: mark the PR ready, then run `--confirm` again. A head that lacks the tip but merges
cleanly is not refused. `merge <pr> --ready` runs the same step with `merge_main=True`. It merges origin/<base> into no head: a head that lacks the tip but merges
cleanly is kept, and the green draft run stands (owner, 21:53 CST Dec 7, 2026; decision `merge-needs-current-base`, which holds the earlier owner ruling
`own-840-a-ready-merges-main-skip-page-commits` and its override). Any stale page commit goes out in one plain push. Neither command merges a pull request.
The batch runner readies a PR only with `merge <pr> --ready`, never by a bare MCP or `gh` mark.
A mark that skips the step leaves the page unrebuilt. `--confirm` then refuses it and costs a second CI run (PR 3255 and PR 3472, 2026-11-15).
The tool sends no GraphQL, so its own mark is always refused (`Host.ready`). A successful `--ready` exits 0 and prints "stays a draft (".
So the ready route has three steps, in this order. One: `merge <pr> --ready`, which does what its help text says (merge main into no head: a clean head that lacks the tip is kept, and the green draft run stands; rebuild the generated pages, run the declared ready checks, push when anything changed). Two: after the draft run of the head shows, the runner marks the PR ready by its session's route (route pr-ready-mcp-cloud). Three: `merge <pr> --confirm`. The tool's printed hint gives steps two and three (skill
ci-hygiene). So the branch is final at ready, and the run on that head is the merge run. The step claims no
record numbers. It takes no merge lock. A PR that turns draft after the first read is the one case: the step runs
under the lock that confirm already took, and releases it.
The same two allow rules cover both steps, so no new rule is needed.

The ready pass rebuilds three generated pages (owner, 23:38 and 23:40 CST Dec 3, 2026: "for sure approved" and "agreed", the tool rebuilds and
no manual check; owner, 01:38 CST Dec 4, 2026, question 88, Mac key 89e: approved "do both, in order. 89a lands now: the tool rebuilds all three
pages during the ready pass, each proven, so misses stop this week"). `draft_step` calls `rebuild_pages`: the catalog
generator (the plain run) when the head already tracks `docs/catalog.md`, then the concept write (it writes only a page whose generated lines changed) when the head
tracks at least one concept page, then the records generator, in the merge worktree, and makes one commit with the subject `PAGE_SUBJECT` only when a page changed. It never
creates a repo's first catalog or concept page, and a kind the head does not track starts no generator. This keeps main's call site for the
records rebuild, read at `draft_step`: `--ready`, and `--confirm` on a draft. `heal_page` and the ready confirm still rebuild the records page
alone, and `ready_page_state` and the guard `records-page-ready` still judge only the records page. The open-PR clash is read by the ready checks
(`clash_verdict`, first among them), which run after the rebuild and before the first ci-job run. The pre-ready clash read (`--ready`, `--fast-checks`, `--confirm` on a draft) skips a conflict only when every conflicted path is rebuilt by CI and the merge tool: the records page (`docs/records.md`), the catalog (`docs/catalog.md`), or a concept page whose conflict lies only inside its generated block (`block_only_conflict` in `merge/merge.py`). That test reads the page as `git merge-tree` wrote it, with conflict markers in, and needs one block-marker pair (`concept_block_span`), at least one whole conflict hunk (`<<<<<<<`, then `=======`, then `>>>>>>>`, in that order; a diff3 `|||||||` base line inside the hunk is accepted), and every hunk and every `<<<<<<<` and `>>>>>>>` line between the two block markers. A concept page with a conflict marker line outside the block (its hand text is real), with no marker pair or two, with no whole hunk (a file-level conflict, such as one side deleting the page, writes none), with an unclosed or unpaired hunk, or that cannot be read still refuses. It prints one note line naming the skipped pages. A conflict on any other path, or naming no file, still refuses, and its line names only the conflicted paths that are not rebuilt. The read costs one `git show` per conflicted concept page. The lane lint's clash read (scope `lane`) is unchanged and skips no generated page. A page-only commit (`page_only`) is a commit whose files are all generated pages: `is_generated_page` in `lint/hook_catalog.py`, which accepts the constant
`GENERATED_PAGES` (`docs/records.md`, `docs/catalog.md`) and each concept page (`docs/concepts/*.md` except its README, `is_concept_page`).
`page_is_generated` proves only the pages the commit touches. Records and catalog: byte for byte against the generator at that commit. A concept
page: the text outside its block equals the parent's, and `concept_regenerated` (`lint/check_silent_undo.py`) accepts it (the recorded commits
descend, the block is the render), never `--concepts --check` alone, which passes a hand edit outside the block. A catalog or concept page that fails its proof is
not page-only in any walk that carries a page commit: `claim_only` and `clean_merges_after` (the carry of a review record and of a lint) prove every page commit,
a records-only one too, and the walks that read a commit by its shape (`head_under_claims`, `proven_head` and through it the relayed yes, `relayed_head_holds`)
prove a commit that touches the catalog or a concept page through `page_only` with `proven`. The commit then owes a fix verifier like any commit. One exception:
in those two shape walks a records-only page commit is carried by its shape alone (its subject and files, never the page's bytes), so a hand-edited records page under the page subject still
carries there (note `hand-edited-records-page-carries`). A commit that mixes a
generated page with another file is no page-only commit, and `page_is_generated` refuses it when it touches the catalog or a concept page. The
tool's commit carries a `Drops-lines` line for the records page and for the catalog, and for a concept page only when the head's own generator differs from the base's
(`head_render_differs`) and the concept write itself dropped a line of that page: the page as it stood just before the write against the page after it (`rebuild_pages`). The trailer excuses the page's path for the
whole PR range, so it cannot tell a line the write dropped from a line the lane dropped earlier on the same page; the silent-undo check accepts no new commit shape. The
relayed-yes grant in `.claude/CLAUDE.md` says "a page-only commit": its meaning widens with this ruling (the owner answered "yes" at 09:26 CST Dec 4, 2026, and `.claude/CLAUDE.md` holds the widened sentence). The Lane draft PR grant and rule `git-integration-branch-merge` (lanes joining a batch) carry the same page-only meaning (owner, 14:11 CST Dec 4, 2026, 100a "approved").
Which copy of the generator writes (the Sim Manager's pick after a refuter, not an owner ruling): the pass writes the catalog and the concept pages with the head's own
`lint/hook_catalog.py` when the head has one, else with the tool's copy. The ready check "Hook catalog check" runs the head's copy, and the tool runs from `stable`, which can differ from the head, so a
page written by the tool's copy could fail the head's own check on every rerun. The proof of a carried page commit does not change: the tool's copy for the catalog (`page_is_generated`), the base's generator for
a concept page (`concept_regenerated`). When the two renders differ, the tool's page commit is not proven, so it carries no relayed yes and its head gets its own checks. The records step stays the tool's copy
and runs last, so the records page is the tool's render even when the head's plain run wrote it first. The silent-undo check renders a concept page with the base's generator, so a page the head's copy
rendered may drop lines the base's render keeps: that is why the commit then carries the `Drops-lines` line above when a line was dropped. This reads the code and no run measured it.
Picks inside that ruling, none of them the owner's words. The Sim Manager's pick, not an owner ruling: the always-on `Drops-lines` trailer for the
records page and the catalog; the generator used for each page kind (the plain run for the catalog, the concept write for concept pages). The Sim Manager's pick on a review finding, not an owner ruling (the brief does not hold it): the
tracked-only rebuild (the pass never creates a first page). The builder's picks: the mixed-commit rule; the proof in a walk that reads a commit by its shape is made inside `page_only`,
so each walk proves a catalog or concept commit itself, and no walk reuses another's proof (no cache); the fetch of `origin/roadmap` before the concept write, chosen over skipping the concept rebuild when the
local ref does not descend from the page's recorded store commit, because it is one call and the write then reads the newest store. A failed fetch refuses when this checkout holds a copy of the ref,
which may be behind; a checkout with no copy leaves the absent store to the generator, which stops.
Known and left: the printed lines still say "records page" for a catalog or concept push, because a guard and a test pin those forms; a
hand-edited records page still carries in `head_under_claims` and `proven_head`, which carry it by its shape (note `hand-edited-records-page-carries`); a confirm proves the same top commit again in each walk (note `confirm-repeats-page-proofs`).
Cost (one timing each on the PC, Dec 3, 2026): the catalog generator about 15 s and the concept write about 14 s per ready pass, the concept write after one `git fetch` of `origin/roadmap`. A relayed-yes confirm walks the same top commit
at least four times with no cache between the walks (the relayed-head check in `main`, `relayed_head_holds` in `confirm`, `head_under_claims`, `proven_head`), and `clean_merges_after` adds one more when it carries a review record or a lint.
Each walk makes the page proof again for a commit that touches the catalog or a concept page. The total is unmeasured, and so is a proof's time: the 15 s and 14 s above are write times, not proof times. A records-only commit is unchanged (at most one records-only run, median 0.56 s).

Take a ready PR on the default branch with no record number to claim or resume. Unless the base sets requiredChecks "none" (below), when its rebuilt page would
change the tree, `--confirm` refuses before any wait, claim or push. The refusal and the preview name
the remedy: return the PR to draft (route pr-draft-mcp-cloud), run
`merge <n> --confirm` on the draft, then mark it ready after its draft run shows. A head that holds a
Record-claim on a base with no stamp kinds first reverts that claim commit, since the draft step refuses a
claim head. A push that changes only docs/records.md after a head whose run was fully green starts no
second full run of the jobs. CI scope turns off the job and suite flags for that push (`.github/scripts/ci-scope.sh`,
`green-head.sh`): a records-only change skips every suite job and the `checks` lint job, and the all-jobs-passed rollup
passes (ruling own-830-c, the records-only CI skip; item 857 b). The `scope`, `nightly-skip` and `push-skip` jobs still run to decide it.
The job and suite flags cover the macOS, Windows, pointer, guard, shoot, mutation and sweep work. CI scope also turns
off the mutation report. The merge
tool heals a ready PR's stale page itself, on the default base, under any merge.requiredChecks (page item 926 a, 14:32
CST, 2026-11-16 for "none"; ruling own-merge-on-lint-pass, 2026-11-15 18:21 CST): one `--confirm` merges the base in when
the base gained a record, pushes one page commit, and merges that sha. Under "none" it waits only for GitHub to show the
pushed head. Under a list or "protection" it reads the green checks of the proven head under those commits and waits on
none (decision `merge-needs-current-base`). A base that moves after the push refuses and keeps the commit. A stale page
with no green proof refuses, and the records push before ready stays. A current page makes no
commit. A claim stays at confirm under the lock, so its numbers are free on the base tip, as before. The
claim commit carries the rebuilt page, so the claim and the page share one commit.
One full `checks` run after the records step took 44 min (run 43583006785, PR 3349 head 3128df369, 09:58:07Z to
10:42:39Z by the GitHub REST read; n=1). Other repos are unmeasured. The page changes in about 1 of 3 to 1 of 2
PR merges (triage's approximate walk of PR merges, two overlapping windows: 4 of 11 since Nov 13, 20 of 38 since
Nov 10). The draft step refuses a claim head,
so the claim cannot move earlier. A resumed claim with a stale page still pushes the page, for the same
reason. When only `docs/records.md` conflicts with the base, a ready `--confirm` on the default base repairs it and
keeps the proof (owner ruling 22e, the records-page repair, 11:02 CST Dec 1, 2026, typed "approved"):
"repair and keep the proof. The tool takes main's index, merges main in, rebuilds the index, and keeps the
existing proof. Gain: no lost pass and no extra CI run. Lose: the repaired head has no CI run of its own; a
clean merge of main already carries proof that way today." It pushes three commits: the base's page, a clean
merge of the base, and the rebuilt page. Only that exact form carries the proof (`proven_head`). The review on the PR's head covers the repaired head, because the repair adds only the base's page, a clean merge of the base and the rebuilt page. A conflict on
any other path, a claim to make, a draft, and `--ready` still refuse. A 22e merge can rest on a lane-lint PASS
alone here, because this repo's requiredChecks is first-proof. The preview names the repair. A rebuild that
changes nothing refuses, so the run pushes nothing. Owner ask to stop the double CI run: Oct 31 14:12 CDT,
repeated Nov 1 20:51 CST.

A lane never commits a change to `docs/records.md`, not even one made by `lint/hook_catalog.py`, except a commit that deletes the page while that commit's `.gitignore` lists it (an exact line, no later `!`; Sim Manager's pick, not an owner ruling). PR CI
already accepts a stale page (`lint/hook_catalog.py --check` waives it on a PR run and on a dispatched run of a branch other than main). The guard `records-page`
refuses a lane commit whose staged `docs/records.md` differs from the page on the lane's base, except a commit that deletes the page while its `.gitignore` lists it. A merge of
the base into the lane brings the base's page, so it is allowed. The guard needs no exception for the tool:
it judges Claude's own Bash commands, and the tool's commit runs inside the tool.
The guard runs before the generator, so it cannot tell whether a chained `generator && git add && git commit`
will change the page. It refuses such a chain even when the page ends unchanged. The refusal is exact for what
it can see.

A merge commit of a past base tip is allowed too. A lane merges the base, takes the page the merge brought,
and the base then moves on, so that page is no longer the base's. The guard allows the commit when the page it
would hold has the exact blob id of the page at MERGE_HEAD, and one of two things holds. One: MERGE_HEAD is a
commit on origin/<base>'s first-parent line (a past base tip). Two: some best merge base of HEAD and MERGE_HEAD (`merge-base --all`) is no
ancestor of origin/<base>. Two is a stacked lane: it was cut from a branch that main has not merged, and
MERGE_HEAD is that branch moved on. A lane cut from main has every best merge base on main, so it gets no pass
from two. Two cannot tell the lane's base from a sibling lane that shares its unmerged history. A sibling's page
passes the same way, and the merge tool rebuilds the page before ready.
A commit in the base's history off that line, such as a lane branch already merged into the base, is refused. A
rebuilt page, a page of a merge of any other commit, a page taken after `merge --quit` are refused. A failed
MERGE_HEAD page read or first-parent read refuses the commit. A failed merge-base read, or an is-ancestor exit
other than 0 or 1, gives no pass from two and falls through to one. Every other failed read stays no hit, except the `.gitignore` read on a page delete, which refuses (below). The guard runs before the chain, so it reads the page as
it stands at the hook.
Cost: three more git reads, `rev-parse MERGE_HEAD MERGE_HEAD:docs/records.md`, `merge-base --all HEAD MERGE_HEAD` and
`rev-list --first-parent origin/<base>`, plus one `merge-base --is-ancestor <merge base> origin/<base>` per best merge base (unmeasured). They run only
on a commit the guard would otherwise refuse, so an allowed commit and a commit with no records page make the
reads they made before. The rev-list prints one id per base tip, under the 10 s read limit, and a timeout is a
refusal. On a delete of the page only, the guard also reads the `.gitignore` the commit holds and lazily imports `hook_catalog` (unmeasured). A commit with paths holds the working-tree file when a path names `.gitignore`, else HEAD's (`git cat-file -p HEAD:.gitignore`). An earlier `git add` in the same call that reaches `.gitignore` (`add -A`, `add .`, `add .gitignore`) makes a commit without paths read the working-tree file, as it does for the page, with no `ls-files` read. Else a commit under `-a` runs `git ls-files -- .gitignore`, then reads the working-tree file when git tracks it (even after `git rm` of the page), else the index copy. Any other commit runs `git cat-file -p :.gitignore`. A failed read there refuses, a failed `ls-files` read under `-a` included, whether it gave no answer or a non-zero exit. No file, no timer, no new process beyond those git calls. Measure: the `records-page` family has 113
cases (111 run, 2 skipped on Windows; `hooks/test_guard.py`); how often a real lane hits it is unmeasured. A chain that rewrites the
page before its commit is judged on the page as it stands at the hook, not the page the chain leaves (debt
note `records-page-chain-edit-after-read`, the same class as the base-page pass). A chain
that takes MERGE_HEAD's page into a tree that does not hold it yet is refused; split calls pass.

The heal stops when the generator writes no page for a conflicted page. The merge runs only the records
mode of the generator (`--records-only`). A broken generator import prints one line. The heal-wait stop
paths have tests. `RECORDS_HEADER` in `hooks/guard_merge.py` copies the first line of `RECORDS_INTRO` in
`lint/hook_catalog.py`, and a pin test compares them.

Reason: a hand-kept index goes stale at the first merge that forgets it, so the tool owns it. Lanes that
each rebuilt the page conflicted on it in three batches. A rebuild at confirm came after the ready run: 15
of 50 merges to main, Oct 24 to 31, ended on that commit and ran CI twice. None ended on a claim commit.

Kind: build
Plan: docs/decisions/records-index-at-merge.md#ruling (all)
Home: lint/hook_catalog.py
