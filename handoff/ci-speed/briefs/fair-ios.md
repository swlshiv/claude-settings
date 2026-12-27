# Lane `lane/fair-rows-app`: compliance rows a good app repo cannot pass

Files: lint/compliance_probes.py (functions named below only), lint/test_compliance_probes.py, lint/layout.json, docs/decisions/one-layout-every-repo.md. The skill text is another lane's: name in the report each sentence of skills/compliance-check that your change makes false.

Ids: p1-3, self-3, run-a-1, run-b-1 (xcode-N); p2-2, run-b-5 (excel); rules-b-1, p1-10, run-b-7 (old notes file); run-b-2 (token file); p1-2 (native-only design); run-a-5, code-3 (ci checks); run-b-9 (slow tests); code-1 (unreadable file); code-4, p1-14 (make variable); code-5 (excel action).

1. **`ci runner`**: accept a label `xcode-<N>` when N is greater than the Xcode major of the pinned image, held as a constant beside `IOS_RUNNER`. An older one, `xcode-latest` and `macos-latest` stay gaps. The detail names the label and why it passes. Re-point `test_a_preview_xcode_label_is_a_macos_image_and_not_the_pinned_one`. Grounds: skill ios-apps ("A newer SDK may be on a preview image") and the owner's ruling in home (2026-11-12 23:20 CST, item 178 a, "keep the ios job on the xcode-27 runner").
2. **`excel`**: n/a for the whole group when the extras file names another `kind` and the repo tracks no VBA export and no macro-capable workbook. With no extras file or no kind, today's grade stays.
3. **`debt-notes`**: `"set": "optional"` in lint/layout.json. The rule says the old notes file takes deletes only, so a repo that emptied and deleted it must pass. Rewrite the core list in decision one-layout-every-repo to match. Check who else reads `debt-notes` first.
4. **`token file`**: a source file that says another file "is generated from this file" is a source. A file that says "This file is generated" stays an output.
5. **`design`** in a repo whose every screen file is `.swift`: `screens named`, `sizes`, `themes` and `screenshot command` are n/a with that reason. The hand row screen-checks still asks for the checks. A repo with one web screen keeps today's grade.
6. **`ci checks`**: count a compile or a package test only in a job that can run on a ready pull request with no label (reuse the `unlabeled` reading that PR 5746 put in `CiWorkflow`), only in a real command, never a step name or an `echo`; drop `test-without-building` from the compile hits.
7. **`slow tests`** with a tracked `.xcodeproj` and no project.yml: read the scheme's testable targets and their product type, and count UI only for `bundle.ui-testing`. Unreadable stays a gap.
8. **Unreadable file**: in probe_lanecap, probe_playwright and probe_ios a needed file that cannot be read is `unknown` and named. A gap already found stays a gap.
9. **`ship path`**: expand Make variables before the match; keep the unset `SHIP` form.
10. **Shared Excel actions**: match the claude-settings repo by the constant the module already imports.

Then run each changed probe on the six clones, before and after, and put the table of changed lines in the report. No line may turn from a true gap into a pass.
