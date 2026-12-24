# The generated index lives on branch `pages`; the merge tool does not handle it

## Ruling

Each repo that keeps records has one generated index. It has three kinds of page: `docs/records.md` (a line per decision and debt), `docs/catalog.md`, and the generated block of each page in `docs/concepts/`. Only the generator writes them. A branch never edits them by hand.

CI writes them to the orphan branch `pages` after each push to main. Each page names the commit it was built from. No pull request carries them (owner, 2026-12-12 15:13 CST: after each push to main, CI rebuilds the generated index on a branch of its own, and no pull request carries it).

Main tracks no page with text. Claude-settings lists `docs/records.md` and `docs/catalog.md` in `.gitignore`. Each concept page keeps its title, hand text and `## Members` on main, with its generated block empty (owner ruling 111c, 2026-12-04 about 23:16 CST: move all three kinds off pull request branches now, at the price of the largest build, which reaches child repos). Owner, 2026-12-05 01:27 CST (ruling 108a): CI rebuilds after every merge to main, so the copy is behind main only for the few minutes CI takes.

Owner, 2026-12-19 19:24 CST, picking "Run the pages job: I build a shared action first, then change four files in each child repo", and typing: "This. Child repos are supposed to mimic claude-settings' practices". Child repos run the same job.

Owner, 2026-10-31 14:12 CDT, repeated 2026-11-01 20:51 CST: asked to stop the double CI run.

Owner, 2026-12-04 09:26 CST: "yes" to the relayed-yes grant read as a page-only commit. Owner, 2026-12-04 14:11 CST, 100a, "approved": the lane draft PR grant and rule `git-integration-branch-merge` carry the same page-only meaning. The relayed-yes grant in `.claude/CLAUDE.md` holds the widened sentence. The tool now writes no page commit, so that sentence covers no commit. Whether the grants drop it is page item 1298, open with the owner.

The picks inside those rulings are not the owner's words:

- The job is its own workflow, `.github/workflows/pages.yml`, with its own concurrency group. It runs beside the checks run.
- The branch is an orphan. Each link of a page is absolute to main, because a relative link would end in a page the branch does not hold.
- The job checks out main's tip, so a re-run never writes an older index.
- The shared action `actions/pages` is the job's one home. Each child repo is to call it.

## What the merge tool does now

- It commits, pushes, heals and repairs no page. It runs the generator for one read only: the silent-undo check (`undo_check`) runs it when a records page that a repo still tracks has lost lines.
- It carries no proof, review record or relayed yes across a commit whose files are all generated pages.
- No guard refuses a commit for a generated page.
- `merge <pr> --ready` is the draft step. It runs the gates and the ready checks, pushes nothing, and merges main into no head. A head that lacks the tip but merges cleanly keeps its head, and its green draft run stands. A conflict stops the step (on a base that is not the default, only where the repo declares ready checks). After the gates and checks pass, it marks the PR ready (`Host.ready`): with `gh pr ready` on a computer, and in the cloud by REST (route pr-ready-gh-api-cloud; `Host.cloud_ready` in `merge/merge_host.py`). When the mark is refused, or the pull request still reads as a draft, the run exits 0 and prints "stays a draft (" with the reason (`merge/merge_ready_pass.py`, the ready run's last lines). A ready pull request at an unchecked head, or a failed read-back, stops the run (`Host.cloud_ready`).
- The order is: `merge <pr> --ready`, after the review; then, when it prints "stays a draft (", do what the reason after it says; then `merge <pr> --confirm`.
- A conflict on `docs/records.md` or `docs/catalog.md` alone is no clash in scope `all` or `ready`. One line names the skipped pages. A conflict on a concept page, or on any other path, is a clash. Scope `lane` skips nothing.
- A head conflicts with the base on pages that the base's `.gitignore` lists and the base does not hold, and on nothing else: the stop of `holds_base` names `git rm` as the settle. When GitHub already reads a ready pull request as conflicting, `merge <pr> --confirm` stops in `refuse_bad_pr`, which names no `git rm`. With no conflict, that read names no page. `lint/hook_catalog.py --check` finds a tracked page that `.gitignore` lists. It runs in CI, and in the ready checks of a repo that lists it there, as claude-settings does.

## Cost

- The pages job: one runner job per push to main. It makes at most two `git ls-remote`, at most one `git fetch --depth 1` each of `pages` and `roadmap`, and at most one `git push` of `pages`. Run time on a runner is unmeasured. The branch gains one commit per push to main, unmeasured in size.
- `lint/test_pages_script.py` pins the script (step "Pages script fixture suite" of `checks.yml`). No test runs the workflow itself.
- The merge tool no longer walks or proves page commits.

## Built

- `lint/hook_catalog.py`: `--out DIR` with `--link-base URL` and `--built-from SHA`. Each page names `Built from commit <sha>` under its title. `--records-only` writes or checks `docs/records.md` alone.
- `--concepts`: reads each concept page and writes none. `--concepts --out DIR` writes each page filled from the ruled store, with `Built from store commit` and, where it lists a record, `Built from records commit`. `--check` is red for a block with text, for a member record with no file, and for a decision that no page lists. It reads no store.
- `.github/scripts/pages.py`: commits the pages onto `pages` (parent: the branch tip; message line `Pages-source: <sha>`). It never pushes with force and writes no other branch. A run whose pages equal the tip's makes no commit. Its UNKNOWN (exit 2) covers a missing `LINK_BASE`, a generator that exits 2, and a generator that writes no page while `pages` stands. A generator that exits 1 or a failed push prints `pages: failed:` and exits 1. Calls to origin carry the token. A call to origin that gets no byte for 600 s ends by git's own silence stop (decision `hang-stop`). No wall-clock cap is set.
- `.github/stamp.json`: `pages` is in `keepBranches` and `ignoreChecks`. The merge tool's red-main and head readers leave the `pages` run out by its name. So no other workflow may take the name `pages`: `lint/check_stable_readers.py` refuses a tree where one does.

## Child repos

- Each child is to call `actions/pages`. The files each child needs are: the tracked copy of the page deleted, the page listed in `.gitignore`, a workflow that calls the action, and `pages` in `keepBranches` and `ignoreChecks` of `.github/stamp.json`. A checkout with no `settings.json` gets the records page alone, with no catalog (the lane's pick, not the owner's words).
- Session pick, not the owner's ruling, 2026-12-22 23:41 CST, under rule `parallelism-keep-going`, after a refuter agreed: land slice F's records part without waiting for the child repos that still tracked the page then (banchi, q_max). The guard removals ship in the same change as the merge-tool removals.
- Cost of that pick: such a repo gets no page rebuild until its own removal PR merges. Its docs check can go red when a listed record is deleted or renamed. The hand fix is to run the generator, or to drop the dead row.
- Calls the action (2026-12-23): degen, joyous, home, mailaudit, ios-adblock, banchi. Still owed: q_max. frag-head-beta keeps no records, so it needs none.

## Reason

A hand-kept index goes stale at the first merge that forgets it. CI owns the index now, so no lane rebuilds it. Before this change, lanes that each rebuilt the page conflicted on it in three batches.

## Measured before the removal (not measured again)

- The catalog generator took about 15 s per ready pass (one timing on the PC, Dec 3, 2026). That write time is not a proof time.
- A relayed-yes confirm walked the same top commit at least four times, with no cache.
- The page changed in about 1 of 3 to 1 of 2 PR merges (triage's approximate walk, two overlapping windows).
- One full `checks` run after the records step took 44 min (run 43583006785, PR 3349, n=1).
- A records-only commit took at most one records-only run, median 0.56 s.
- The `records-page` guard family had 113 cases (111 run, 2 skipped on Windows).

Kind: build
Plan: docs/decisions/records-index-at-merge.md#ruling (all)
Home: lint/hook_catalog.py
