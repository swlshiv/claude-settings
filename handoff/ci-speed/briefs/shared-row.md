# Lane `lane/shared-row-by-path`: an exception row for shared files is judged by its own files

Read briefs/common.md first. Base: origin/main, once PRs 5834 and 5835 are both on it.

**The gap** (found by the compliance session, mail 43c67e06e396, 01:11 CST Dec 25, 2026). skills/ci-hygiene/pick_check.py picks the tests of the newest 20 changes only. The `shared` line therefore names a wide file only while a recent change touches it. The class `Exceptions` in lint/compliance_probes.py calls a row stale when its item passes. So as soon as the newest 20 changes hold none of the files in degen's row (`server/api.py`, `server/db.py`), `strict` says "`test-pick: shared` passes in degen, so delete the row" and fails. That is false: both files still pick over half of the suites. The other side of the gap: a file of the row that fell under half is never named while another file of the row is still wide.

**The change.**
1. pick_check.py takes `--also <path>`, any number of times. Each such path is picked like a changed path, by the same pool, once, and is judged by the same rule as `shared` (more than half of the counted tests). It joins no other count: not `changes`, `skip-any`, `no-rule`, `gone` or `every-test`. The report gets one line per such path, of a new line kind in `LINE_KINDS`, for example `also: <path> <picked>/<total> wide`, `... narrow`, or `... gone` for a path that HEAD does not hold. A path that a recent change touched too costs no second select. Without `--also` the report is byte for byte as today.
2. `strict` passes the paths of this child's `test-pick: shared` row, and only then. No child without a row pays anything.
3. The row is in use when at least one of its paths is wide, touched or not. A path that is narrow or gone is a miss of the list: "`<path>` picks <n> of <total> now, so take it out of the row". The row is stale only when no path is wide. An unread answer (a failed or hung select) makes neither: the row stays, and the run is unknown as today.
4. An excused wide file that no recent change touched prints nothing as `excepted`. Say in the last lines that the row is in use and why, in one line, so that the reader sees it: `exceptions: in use - test-pick: shared: server/api.py 213/319 (no recent change)`. It is no miss.
5. Everything else about a row stays: a `shared` line that names another file is a miss; a cut list is a miss; the grant rules.

Texts: decision strict-run ("The exception list (lane 2)", the bullet on a row whose item passes), the module docstring of both files, skill ci-hygiene where it lists the pick check's lines, and the page of skill compliance-check that names the line kinds, if one does.

Red cases: a row whose files no recent change touches, both wide: no miss, one "in use" line; one wide and one narrow: a miss that names the narrow one; both narrow: stale; one gone; a select that fails for one path: unknown, and no "delete the row"; a changed path that is also in the row picks once; `strict` on a child with no row starts pick_check with no `--also`.

Prove it for real, read only, on /home/user/degen (fetch origin/main, read it from a worktree or as common.md says): pick_check with `--also server/api.py --also server/db.py --also server/media.py --also server/models.py`, with the time against a run without it.

## Fix pass after round 1 (PASS at 7cb63a691ab1519e0dd337f57182482426b01a6b): three small findings, all fixed before the pull request opens

F1. **A row file that no rule names a test for reads as narrow.** `path_tests` returns None for it: the path runs every test. The report prints `also: <path> 0/N narrow`, and strict says "picks 0 of N now, so take it out of the row". The reason is false. Print a state of its own for that path, for example `also: <path> no rule`, and let strict name it: a miss of the picker's map ("no rule names a test for `<path>`"), never "narrow", and never "delete the row" for that reason alone. The third value of `path_tests` (missing tests) is dropped for an `--also` path: a file whose listed tests are gone must give the `missing-test` line that a changed path gives.
F2. **Two old sentences** still say that a row whose item passes is stale: docs/decisions/strict-run.md, the bullet of the exception list, and the docstring of `Exceptions` in lint/compliance_probes.py. Rewrite each in place, for the shared row too, and drop what the new text says twice.
F3. **A shared row of another grade** (`gap`, `out`) excuses nothing, since the item grades `partial`, but reads as in use. `Exceptions.fault` refuses it: the grade of a `test-pick: shared` row is `partial`.
