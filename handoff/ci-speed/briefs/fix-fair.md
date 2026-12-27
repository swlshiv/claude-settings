# Fix the round 1 findings of lane/fair-rows-first (PR 5801)

Read common.md first, then fair-first.md (the lane's own brief). Round 1 was a FAIL at 9da3ffc77eaead81c32d34da0eb00a71343273e8. Keep the lane's earlier commits: d04c707a78 (tests) and 9da3ffc77e (build).

## F1, blocks: one line that names two macOS images

`lint/compliance_probes.py`: `MACOS_IMAGE` captures only the first macOS label of each `runs-on` / `os` / `labels` line, and `probe_ios` grades that one. So a stated xcode-27 hides an image beside it. Both of these give `ci runner: pass` today, and both must be a gap:

- `runs-on: ${{ x && 'xcode-27' || 'macos-latest' }}`
- `os: [xcode-27, macos-latest]`

Fix: match the line, then read every macOS label on it. Each label is graded on its own: a floating label (`macos-latest`) or an xcode-N older than the pinned one is a gap, whatever stands beside it. A line such as `'xcode-27' || 'ubuntu-latest'` (repo home has one) reads as before.

Cases to add beside the lane's own: a stated xcode-27 with `macos-latest`, and with an older xcode-N, on one line, each in the expression form and in the flow-list form. Controls that stay a pass: xcode-27 beside `ubuntu-latest`, and two good labels on one line. Also a label inside a comment on that line, which must not count.

## F2, small: a stale sentence on Excel

`lint/compliance_probes.py` module docstring (near line 55) and `skills/compliance-check/SKILL.md` (near line 46) still say that any repo with a tracked workbook is graded, and that only a repo with no Excel file is n/a. A repo of another kind with only `.xlsx` or `.xltx` files is now n/a too. Add that in a few words, or point to probes.md. PR 5793 also edits SKILL.md: merge origin/main first, and keep its text.

## F3, small: `xcode-latest` beside a pinned job

`MACOS_LABEL` does not match `xcode-latest`, so a repo with one macos-26 job and one xcode-latest job gets `ci runner: pass - macos-26`. The lane's brief says xcode-latest is a gap. Let the label match it, so that it grades as floating. Add the case: a pinned job in one workflow, xcode-latest in another.

## Proof

- Classes Ios, Excel and Layout of lint/test_compliance_probes.py pass.
- `ios`, `excel` and `layout` on the six child clones print the same lines before and after this fix.
