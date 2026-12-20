# Generated pages off PR branches: slice G (child repos), Dec 19 2026

Plan only. Nothing is built. A Plan agent wrote it, a refuter answered "revise", and the lane folded the revisions in. Read at main 1967dcb608. "Child repos" are the rows of `docs/children.txt`.

## Open question for the owner (Q2 of generated-pages-move-build-plan)

What do child repos do with the records page?

- **(b) Keep no stored page (lane's pick).** Delete the page and list it in `.gitignore`. The merge tool then makes no page commit (`rebuild_records`, `merge/merge.py`; decision records-index-at-merge).
- **(a) Each child runs the pages job**, as the Dec 4 plan recommended.

(b) changes the Ruling of decision records-index-at-merge (lines 5-6), which says CI writes the page to the branch `pages` in each repo that keeps records. So (b) needs the owner's word.

## Measured (30 days to Dec 19, all child repos together)

- Commits titled "Rebuild the records page": 172 (recount by the lane, from fresh clones). The Plan agent counted 188 page commits by a wider match.
- Merge conflicts on the page: 6, of which 3 on the page alone (Plan agent; not rechecked).
- No child repo has a merge queue, so there are no queue drops. Extra CI runs from page pushes: unmeasured.

## Build under (b)

1. One claude-settings PR: rewrite records-index-at-merge (lines 5-6, 8 and 16) and the GLOSSARY row "generated index". Optional in the same PR: `agents/reviewer.md` line 92 tells a reviewer to run `lint/hook_catalog.py`, which no child has; drop that fallback and keep the grep.
2. One PR in each child that tracks the page: `git rm docs/records.md`, a `.gitignore` line, and the trailer `Drops-lines: docs/records.md -- a generated page, rebuilt by the generator`.
3. One PR in the child that has no page yet: the `.gitignore` line only. Without it, its first record makes the merge tool commit a tracked page.
4. Check per child: the next ready pass pushes no page commit, and `git ls-files docs/records.md` prints nothing.

No edit to `merge/merge.py`, so no clash with the lane that splits it. No claude-settings test should go red (not run). Child suites were not run: run them in each PR.

## Build under (a)

Extra, before any child: a composite `actions/pages/action.yml` that runs `.github/scripts/pages.py` with the tool's generator (`pages.py` defaults to the checkout's own generator, which no child has), then on `stable`. Each child then needs 4 files: the delete, the ignore line, a caller workflow, and `.github/stamp.json` with `pages` in `merge.ignoreChecks` and `keepBranches`. One Actions run per push to main, also in private repos (cost unmeasured).

## Slice F after G

F starts when every child's G PR has merged and a REST read shows no open PR head, in any repo the tool serves, with a page commit (generated-pages-move-build-plan). Until then the page code in the merge tool stays.
