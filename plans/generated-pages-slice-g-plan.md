# Generated pages off PR branches: slice G (child repos), Dec 19 2026

Plan only. Nothing is built. A Plan agent wrote it, a refuter answered "revise", and the lane folded the revisions in. Read at main 1967dcb608. "Child repos" are the rows of `docs/children.txt`.

## Child repos: each runs the pages job (ruled)

Ruling own-child-repos-run-pages-job, 19:24 CST Dec 19.

## Measured (30 days to Dec 19, all child repos together)

- Commits titled "Rebuild the records page": 172 (recount by the lane, from fresh clones). The Plan agent counted 188 page commits by a wider match.
- Merge conflicts on the page: 6, of which 3 on the page alone (Plan agent; not rechecked).
- No child repo has a merge queue, so there are no queue drops. Extra CI runs from page pushes: unmeasured.

## Build

First, before any child: a composite `actions/pages/action.yml` that runs `.github/scripts/pages.py` with the tool's generator (`pages.py` defaults to the checkout's own generator, which no child has), then on `stable`. Each child then needs 4 files: the delete, the ignore line, a caller workflow, and `.github/stamp.json` with `pages` in `merge.ignoreChecks` and `keepBranches`. One Actions run per push to main, also in private repos (cost unmeasured).

Check per child: the next ready pass pushes no page commit, and `git ls-files docs/records.md` prints nothing. The merge tool needs no edit. Child suites were not run: run them in each PR.

## Slice F after G

F starts when every child's G PR has merged and a REST read shows no open PR head, in any repo the tool serves, with a page commit (generated-pages-move-build-plan). Until then the page code in the merge tool stays.
