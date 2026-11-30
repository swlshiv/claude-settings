# OFCI session's gripes list, cross-checked against the open sheet (11:25 CST Nov 30, 2026)

Source list: `C:\Users\ShivamSemwal\Clones\ofci-cap-interest\local\claude-settings-gripes-merged.md` (the OFCI capitalized interest session, another repo). Its header says 71 rows; it holds 75. It numbers 72 and 73 twice, so they read 73a, 72a, 72b, 73b in list order.

Read by one read-only Explore agent (Sonnet, `Audit:` brief), against the open sheet at 487 lines and main d161a76ce6. Sheet line numbers are the lines that agent read. "rel N" is a related sheet line, not the same defect.

Counts: 75 rows. 70 are claude-settings problems (63 yes, 7 part). 21 are already on the sheet (11 of them in part). 49 are NEW and claude-settings. 5 are not ours (rows 5, 64, 66, 70, 71).

Two reads of main that change a row:
- `hooks/reread_check.py:6-7`, commit c44fd3ffc3 (Nov 23): an agent's compaction sets no unread flag for its parent. Row 12's sub-agent part is fixed; the sheet did not say so.
- Rows 23 and 60 are in the code on purpose (`hooks/ci_wake.py:24-25`, `merge/launch.py:81`).

Highest-severity NEW rows (the list's Severity 1): 1, 2, 3, 4, 7, then 8 to 11.

`row | gripe | ours | KNOWN (sheet line, id) or NEW | reason`

```
1 | bg cmd cut at turn end | part | NEW | harness run; rel 404 is a different cause
2 | brake loses uncommitted worktrees | yes | NEW (rel 223,53) | those lines only tune brake values
3 | subagent overwrote lane handoff | yes | NEW (rel 178) | hook text to agents unread; c44fd3ffc3 covers the flag only
4 | workbooks lost, worktree path | yes | NEW | no check on brief output paths
5 | agent .output empty | no | NEW | app file, not ours
6 | switched shared checkout branch | yes | KNOWN part 154 E7 | E7 wants refusal in a checkout the agent did not create
7 | bg exit code of last pipe | part | NEW | Bash tool; `verdict` could add pipefail
8 | past-ruling guard overreach | yes | NEW (rel 314 L14, 377) | those add reads; none fix a wrong cite
9 | agent-role-model refused reviewer model | yes | NEW (rel 137,171,391) | those cover test-author, not reviewer
10 | question forced into Done pick | yes | NEW (rel 178 N15, 377) | N15 has a title only
11 | checked-stamp refused true dates | yes | NEW (rel 385,386) | other stamp defects
12 | subagent compaction marks unread | yes | KNOWN part 49,363,376 | the sub-agent part is fixed on main; the audit cost and write/read frequency are open
13 | compaction-audit multi-refusal | yes | KNOWN 151 R-remedy; 49 | folds "refuses its own remedy" cases
14 | fg-bash-while-bg refuses calls | yes | KNOWN 26 Q25, 40, 62 F29, 431 | PR 3991 exempts the merge tool; python, gh and git calls stay refused
15 | brake stops mid-check | yes | NEW (rel 223,68) | no partial-verdict item
16 | agent not resumable, tree gone | yes | KNOWN 44 Q5, 181 N21 | rule change queued
17 | no worktree of old commit for red | yes | NEW (rel 433,154) | 433 is a "too complex" refusal, not worktree add
18 | inbox same-minute headings | yes | NEW (rel 388) | other inbox defects
19 | git-env-set refused scratch index | yes | NEW | no sheet hit
20 | other-checkout vs merge tool push | yes | NEW (rel 318,329) | K28 covers cd reads only
21 | builder can't edit local/ staged | yes | NEW | no sheet hit
73a | worktree removed under live agent | yes | KNOWN part 44 Q5 | Q5 cites mid-run removal; no refusal item
72a | red-run "git archive exited 141" | yes | NEW (rel 433,438) | hooks/tree_export.py:70-71 emits it; cause unmeasured
22 | peer-relayed grant vs rule | yes | KNOWN 347 relayed-owner-words-count | same conflict
23 | CI note in no-CI repo | yes | NEW (rel 19,302,393) | by design at ci_wake.py:24-25
24 | report guard on no-landing turn | yes | KNOWN 378 T4 (376) | exact title
25 | push turn then merge: two reports | yes | NEW (rel 378,376) | a different trigger
26 | "waiting on own bg" notices | part | NEW | no hit
27 | full suite up to 3x per round | yes | NEW | no hit
28 | handoff rewrite at threshold | yes | NEW (rel 49,103,363) | those cover write/read frequency
29 | audit agent misses newest handoff | yes | NEW | no hit
30 | silent-undo reads rewrite as drop | yes | KNOWN 420 | superset rewrite
31 | silent-undo trips on join | yes | NEW (rel 420,331) | refusal comes only at preview
32 | prose judge late, small share | yes | KNOWN 408,409,415,247 | covers owner quote and merge-only firing
33 | prose judge unbacked, timeouts | yes | KNOWN part 409,247 | timeout and call cap not covered
34 | bounded preview read drops reasons | yes | NEW | no hit
35 | records-page guard literal number | yes | NEW (rel 437,400) | other defects of that guard
36 | ready-mcp-mark-guard unread output | yes | KNOWN 140 R-ready-subagent, 447, 443, 439 | 447 holds the remedy-text fix
37 | cite-by-id vs heredoc body-file | yes | KNOWN part 440 | title names the body-file reader
38 | other-checkout read probes | yes | KNOWN 95 (rel 329,333) | 95 is a copy to scratchpad refused, Nov 30
39 | "too complex" gives no fix | yes | NEW (rel 404,433) | no wording item
40 | python heredocs refused in reviewers | yes | NEW (rel 444,435) | 444 is marked fixed by PR 3801
41 | model-name guard, "design reviewer opus" | yes | KNOWN part 137 N10 (rel 11) | uneven report model-name judge
42 | ps variable read as ps cmd | yes | KNOWN 451 | exact
43 | process-args refused Excel flags | yes | NEW (rel 451) | different read
44 | brief-claim guard on rule text | yes | NEW | no hit
45 | answered guard on non-claim | yes | KNOWN 382 T5 | answered-needs-source refuses a progress line
46 | Recovered guard wants literal word | yes | NEW | no hit
47 | departs-from guard, earlier message | yes | NEW | no hit
48 | inbox wants step on a branch | yes | NEW (rel 143,376) | 143 adds the same demand to the report check
49 | Write guard refused "summary" name | yes | NEW | no hit
50 | scratchpad-owner refuses agent files | yes | KNOWN 328 (rel 444) | agent's own result file
51 | isolation guard refuses own-tree writes | yes | NEW (rel 444,333) | no same-defect item
52 | orphan Excel, nobody's to kill | part | NEW (rel 173 R-ownpid) | re-parenting proof only
53 | brake names no memory holder | yes | NEW | no hit
54 | Explore cannot write, says late | yes | NEW | agents/explore.md:10-11 states it; brief template silent
55 | designer lacks subagent tool | yes | NEW | agents/designer.md:77 critique step
56 | no role can join two branches | yes | KNOWN part 138 R-bd, 139 R-bd-role | merge-by-test-author case
57 | builder starts at main tip | yes | NEW | no hit
58 | git stash refusal, no pointer | yes | NEW | 154 only wishes to refuse stash
59 | --confirm on draft never merges | yes | NEW (rel 402) | 402 fixes the exit code only
60 | "checkout left as is" line | yes | NEW | merge/launch.py:81 prints it
61 | pace number 3 has no source | yes | NEW | no hit
62 | designer rule cost vs tiny change | yes | NEW | no hit
63 | pick guard names no rule | yes | NEW (rel 178,377) | message wording
64 | org notice on agent reports | no | NEW | organization instruction, not ours
65 | SendMessage no read receipt | part | KNOWN 188 N23 | N23 folds that gripe title
66 | PowerShell $_ through Bash | no | NEW | harness shell expansion
67 | process-args refusal, Unix remedy | yes | NEW (rel 451) | no hit
68 | python -I -m unittest in briefs | part | NEW | brief templates, no decision
69 | Audit: marker wrong word | yes | NEW | no hit
70 | run_month.py stops on red | no | NEW | other repo
71 | sandbox refuses git -c push | no | NEW | no sandbox setting in settings.json
72b | read-only agent ran git checkout | yes | KNOWN 154 E7 | the same incident, 10:44 Nov 30
73b | month claim read from default | part | NEW | a claim check; no sheet item
```

Not checked by Sim Manager row by row: this is one agent's read. Before a NEW row is fed, the feed's own `Sheet check:` search runs again.
