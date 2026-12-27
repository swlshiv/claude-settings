# Lane `lane/rules-lines-uncommitted`: the rules lines helper says when a change is not committed

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main. No plan stage: the change is small.

**Why.** Debt rules-lines-miss-uncommitted (on branch lane/paid-debts-dec26b, pull request 5979; it may not be on main yet). Incident 20:54 CST Dec 26, 2026: a session ran `python3 lint/compliance_probes.py lines . --base origin/main` before it had committed. The helper reads commits only, printed nothing and exited 0. The session took that as "no line is needed" and opened a pull request whose first run was red.

**The work.** `main_lines` / `probe_lines` in lint/compliance_probes.py:
1. When the checkout holds a changed file that the helper would judge if it were committed (staged, not staged, or new and not ignored), it prints one line to stderr that names the files, such as `lines: 2 changed rule files are not committed, so their lines are missing: <files>`, and exits 2, the code that it already uses for "unknown". The lines of the commits still print.
2. Only files that the mode judges count. A changed test or a changed note says nothing.
3. With nothing to judge and a clean checkout, it stays silent with exit 0. Say in the usage text what an empty answer means.
4. Its other callers keep their answer: read who calls the lines mode or probe_lines (cheap-lints, the merge tool, actions/claude-md-cites) and leave a CI checkout, which is clean, as it is.

**Files.** lint/compliance_probes.py, that function only; touch no neighbour line, since other lanes edit this file. The cases in their own class LinesUncommitted of lint/test_compliance_probes.py. Reuse the file's own git reader.

**Records.** The debt's Retire line, when the debt is on main by then: rewrite it to name the class. Else say so in the report, and the parent does it. No other record unless a sentence becomes false.

**Cost.** One `git status` per run of the lines mode.

**Done when:** the case is red first for a staged, an unstaged and a new rule file; controls pass (clean, a changed test, an ignored file, a rename, a path with a space).
