# Lane three-false-refusals-small-fix: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### head
eb36b50ddb7e87fccd44216b0e102a25612c756d

### report
Done: BUILT. Pushed to lane/three-false-refusals from /home/user/claude-settings/.claude/worktrees/wf_3a0901cc-7ec-1.
- Red (allow, want deny): the `~1` loop cases at tests/guard/s32594-worktree-home.py:319 (other-checkout) and tests/guard/s38287-handoff-sections.py (handoff-sections).
- Twin pin (`~` opens the word, stays deny): passes on head; red when `~` is dropped from `_rm_literal`'s regex. check_red_run passes. No mutant added to mutate_guard.py, because the fix will change that line.
- For the builder: `_rm_literal` also reads assigned values (`_rm_values`), so the unrolled `d=.../x~1` must be accepted there too, not only in `_loop_passes`.
Deviations: the commit names Claude Sonnet 5.6, the model that wrote it, not the brief's Opus 5.6.

### unknown
[
 "cheap-lints --diff origin/main: none of the 54 rows ran (cloud session over the load brake's limit)",
 "full guard families and Windows run: not run here"
]

## Stage 2

### head
0c41ca2cf86e3bf594ef6cfb446fe2fff6fe26d4

### report
Done: BUILT. Fixed in `unrolled_loops`' loop reader only (hooks/guard_rm_var.py:137-139): an inner `~` is literal, a word-opening `~` still keeps the loop. `_rm_literal` and the rm rules are unchanged. Pushed to lane/three-false-refusals from /home/user/claude-settings/.claude/worktrees/wf_3a0901cc-7ec-2.
The test-author's note that `_rm_values` must accept it too is not so: unrolled text goes only to guard_checkout and guard_handoff, which read it with `_resolve_vars`. `a:~/x` and `x=~/y` stay literal there and in `shell_abs` (probed).
Checks: families worktree-home and handoff-sections pass. rm-var: 1 of 131 wrong, "2000 unclosed $( spans ... under 2 s" took 4.03 s at load about 14 on 4 cores. Flake from a wall-clock bound; `rm_var_hits` never calls the changed function.
Deviations: cheap-lints --diff origin/main is unknown (load brake, run twice, no row ran); the GitHub draft run must prove it. Commit names Claude Sonnet 5.6, the model that wrote it, not the brief's Opus 5.6.
Next: a test-author adds a planted fault for the word-opening `~` check in hooks/mutate_guard.py; no mutation test was run.

### unknown
[
 "cheap-lints --diff origin/main: no row ran (load brake)",
 "Windows behaviour: not run here, CI's windows job must show the three red cases green",
 "rm-var 2 s timing case on an idle machine"
]

## Stage 3

### head
0c41ca2cf86e3bf594ef6cfb446fe2fff6fe26d4

### verdict
PASS

### findings
[
 {
  "gap": "F1 [Nit] other: bash expands `~` after `NAME=` inside a for word, and the new read takes it as literal",
  "file": "hooks/guard_rm_var.py:138-140",
  "problem": "Under bash, `for i in x=~/y; do echo $i; done` prints x=/root/y (zsh leaves it literal), and `a=b:~` expands too. The new code unrolls these as literal, and its comment says `~` expands only where it opens a word. The probe of `for d in x=~/y; do cp hooks/guard.py $d/; done` reads allow. Both readings are relative paths in the cwd, so I found no verdict that is worse. Claude is unlikely to write this form.",
  "fix": "Optional: also keep the loop when a word matches `^\\w+=.*~`, or note the limit in the comment.",
  "blocks": false
 }
]

### unknown
[
 "PASS, fix check, claude-sonnet-5-6. Finding fixed: the probe of a `for` loop copy into another checkout's `.../RUNNER~1` reads allow at 9c15d3c and deny other-checkout at 0c41ca2.",
 "Probes at head that read allow, so no new false refusal in these: `cp` of `notes.md~ b.txt~` to /tmp, `mv` of `a~ b~`, `git show` and `git diff >` over `HEAD~1 HEAD~2`. A word that opens with `~` (including `~+`) still keeps the loop. `_rm_literal` and the rm rules are unchanged. Test and code changes are in separate commits.",
 "Not run: Windows, so the 8.3 `RUNNER~1` case there is proven only by a Linux equivalent. GitHub CI must show it.",
 "Not run by me: the two test families (the commit records PASS) and cheap-lints (the fixer reports it unknown). CI covers both.",
 "The installed guard refused one of my probe calls (other-checkout). It was a here-doc batch run under red-run that held `cp` from /home/user/claude-settings into `~/saved`, in a loop and without one. I did not re-encode it, so those two verdicts at head are unread.",
 "No mutant targets the new word-opening `~` check by itself. The recorded mutant edits `_rm_literal` on 9c15d3c."
]

