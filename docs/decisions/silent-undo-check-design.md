# One check catches a merge or branch that silently undoes earlier work

## The ruling

`lint/check_silent_undo.py` is the one home. CI runs it on each pull request with `--strict`.
`merge/merge.py` calls it through `undo_check` before it pushes or merges. It reads four things.

- **Reversal.** Landing the branch on upstream puts a file back as an earlier first-parent commit of
  upstream had it: the exact blob, a `-U0` hunk reversed on all but one line, or lines main only added
  that the change removes, even in a hunk that also edits a neighbour. It catches `git revert` of a merged
  PR, a stale copy, and a rebase that took its own side when the lost work is the rebase-base commit or
  later. The branch check has no time bound and no commit-count floor.
- **Lost line.** A merge commit in the branch loses a line one parent added since the merge base. It
  catches a conflict taken "ours" and a hand edit of a merge. A line main only gained is main's. A line a
  commit added on the branch alone is the branch's. A merge of three or more parents is read pairwise: each parent against its merge
  bases with each other parent (`lost_lines`). The merge tool refuses an UNKNOWN that
  carries a finding, and the reason flag cannot lift it (step notes-union-batch-revival).
- **Refs read.** The lost-line read uses upstream, then the first of `origin/HEAD`, `origin/main`, `main` whose commit differs from upstream's. A ref at upstream's commit holds no line upstream lacks, so an unpushed local `main` counts. A `default` argument to `check()` replaces that list. A failed read of upstream's commit is UNKNOWN. Why: with `origin/HEAD` present (every real clone) the check never read local `main`, so a merge that dropped a line held only there passed. The same gap failed 4 `OctopusCommonBase` subtests on a Mac (default branch `main`) and passed on Linux CI. This order is the check's alone. Decision `default-branch-read-order` ("the first ref that resolves wins") governs the branch-delete rule, the sweep and the push guard, not this check. This is a consultant's reading, undoable, not an owner ruling.
- **Revived note.** A note the branch deleted is back at head, because a union merge of main put it back
  (decision `notes-merge-union`). The check replays the branch's own commits and counts copies per note.
  A note is its slug, or its whole line when it has no slug form. A rebase leaves no merge, so it is not read
  (debt `silent-undo-rebase-no-merge`).
- **Lost quote.** The branch deletes a decision record whole, and an owner quote or a guard's mistake and harm
  line of that record is in no place that stays. Owner quote: a span in straight or curly double quotes, outside
  fences, in a unit (a paragraph, list item or table row) that the owner-date readers match
  (`_OWNER_DATE` in `hooks/question_form.py`, `OWNER_CITE` in `hooks/answered_claims.py`, imported, never copied).
  A quote mark inside a code span opens and closes nothing. A code span inside a quote is part of the quote.
  Mistake and harm unit (rule `building-guard-needs-mistake-or-grant`): a unit that holds a `Mistake` or `Harm` label (`Mistake:`,
  `Mistake it stops:`, `**Mistake**:`, also after a sentence), or sits under a heading that names one. A fence that never
  closes hides nothing after it, and a stray quote mark opens no span.
  A unit survives when its text, whitespace collapsed and curly quotes made straight, is in a record that stays
  (not the records index, a note or a test), in `CLAUDE.md`, in a concept page outside its generated block, or in
  a file the record's `Home:` line names. A `Home: rule:<id>` line names no file, so only the other places count.
  A quote of under three words must also sit in a unit that shares its date or clock time with the deleted one.
  A plain `Drops-lines` reason excuses none of this. Only `Drops-lines: <path> -- superseded by <slug>` does, and
  only when `<slug>` is a record on the merged tree whose latest owner date is later than the deleted record's.
  The read judges no edit of a kept file. A record renamed and reworded counts as deleted, so a reworded quote
  of it is lost. Owner rulings with no quote marks are not read. Cost: it runs only when the range deletes a
  decision record, then at most one `git show` per deleted record, at most two `git ls-tree` reads of the record
  folders and concept pages, at most one more `git ls-tree` for each Home name the tree lacks (up to eight per record),
  and at most one `git cat-file --batch` process that reads the kept records. A record with no owner quote and no
  Mistake or Harm unit adds no `ls-tree` read. No process stays running and no file is written.

The escape is the line `Drops-lines: <path> -- <reason>`, one path per line. `bin/merge` reads it from the
commit trailers of the branch and from the PR body. A line with no reason, such as a bare path, excuses nothing. Among commits the oldest reason for a path wins, and a later commit does not replace it. In the merge tool (the CLI and CI pass no body) a PR-body line wins over the commits. Each use prints `ALLOWED <path>: <reason>`. A junk reason passes, so the reviewer reads every
reason. No switch turns the check off.

A refusal prints the whole remedy, so the author can copy it: a commit message between the lines
`--- begin commit message ---` and `--- end commit message ---`. The two marker lines are not part of the
message, and the refusal says to drop them. Then it prints the command
`git log -1 --format='%(trailers:key=Drops-lines)'` to run after the commit. Git reads trailers only in a
message's last paragraph, so the `Drops-lines`, `Co-Authored-By` and `Claude-Session` lines sit together in
one paragraph under the subject. `remedy_text()` in `lint/check_silent_undo.py` is the one home of that text.
The CLI and both refusals of `merge/merge.py` `undo_check` (a finding, and an UNKNOWN that carries a finding) print it.
A refusal for an UNKNOWN with no finding names no drop and prints no remedy.

A deleted debt file has a second escape: a `Retire-run: <slug> -- <run URL>` line that the debt-close check
accepts, in the PR body's last paragraph (decision `debt-close-runs-retire`). It excuses only that debt's path, never
another file, and only a whole delete, not a rename out of `docs/debts/`. Merge tool only: the CLI and CI pass
no PR body, as with a `Drops-lines` line in the body; CI's way out is a `Drops-lines` commit trailer. With no
run reader, or a read that fails, the finding stays. Cost: it runs only in the merge tool, when the scan has a
finding and the body holds a cite. For each flagged cited debt, it runs the debt-close judgment: git reads,
each Retire test in a temporary worktree, and at most one run read. A test proves that
an unflagged close gets no run read. It starts no long-lived process.

- **Body rule.** Drop fenced blocks and `<!-- -->` comments. Skip closing paragraphs that hold only the
  Claude Code attribution line. Read only the last paragraph left, with the trailer rules above.
- **Why the body.** A repo that squashes, or writes its reasons in the PR, could not declare a dropped
  line. A session in another repo that uses `bin/merge` asked for this.
- **Verdict.** When the check finds a dropped line, `bin/merge preview` prints one `BLOCKED: <reason>`
  line and exits 1. An unreadable history is a plain refusal with no BLOCKED line.

**The history audit runs in parallel.** `--history --jobs N` reads one commit per task (merges first, then the
first-parent line) in N processes. By default, N is the number of processors the process may use. The output is that of `--jobs 1`,
which starts no process. A commit that cannot be read is named and ends the audit as UNKNOWN. Stderr gets one line
per 100 items, and one for each item that took over 60 s. A line is compared by `ratio()` only when both quick
ratios, its upper bounds, reach the limit. A process keeps its last 256 `ratio()` results, so a pair among them is
not compared again. A worker ends when its parent is gone, and Ctrl-C stops the audit at once. A pair of very long lines stays slow: no
faster read is used that is not a proven bound of `ratio()`. Why: the serial audit of one repo did not end in an
hour. Cost: N worker processes for the run, and no file.

**The window starts at the fork point,** not at the plain merge-base, which moves to main's tip once the
branch merges main. There is no `--since` time. Reason: a commit-time window let the same shape pass or
fail by its timestamp, and a commit-count floor read old main work that a branch may remove on purpose.

- Fork point: the merge-base of upstream and the parent of the branch's oldest first-parent commit that
  upstream lacks. With no merge-base there, the plain merge-base is used.
- The read covers upstream's first-parent commits from the tip down to the fork commit, against
  upstream's tip. Main work before the fork commit is not read, unless the fork point is off upstream's
  first-parent line.
- A branch cut at main's tip that undoes the tip commit is flagged. This includes a deliberate revert,
  which needs the trailer.

**Required or advisory.** The check is required here, where lanes are short and land through integration
batches. It is advisory in a repo whose long-lived lanes merge main in and then edit main's lines.
Advisory means that the check runs and prints its flags. The batch reviewer marks each flag real or
deliberate, and a real flag stops the merge. It moves to required when a rule separates a deliberate
edit of main's lines from a stale overwrite, with every incident fixture still red.

**The stale green PR.** An older PR overwrites a newer change to the same file. `merge/merge.py` runs the
check in `confirm`, before the claim and any push. It runs it again after the post-wait fetch of the base
tip, right before `gh pr merge`. A red at the second run reverts the claim. Unknown refuses too. Two
changed lines are a new edit, so the reversal dial stays at one line until a measured case says otherwise.

**What is not a loss.**

- Whitespace and blank lines.
- A move, a rename or a reorder: a removed line that the change adds to another file.
- A rename git pairs (`-M`, 50% similar or more): the new file is judged on its edits, as if made in place. Below that it stays a delete and an add.
- A re-wrapped prose line. A short line never passes as a re-wrap.
- A rewrite by the resolver, when a line of the same hunk reads very much like the lost line. Adding
  tokens to a line (a new argument, a trailing clause) is a rewrite. A negation voids that only when it sits
  inside the original words (`deploy now` became `deploy not now`). A negation after the last original word
  is new text beside the old, so the line is not lost, but only in a prose file (.md, .txt, .rst, by lower-cased
  extension). In any other file a negation anywhere in the new line counts (`retry = 3` became
  `retry = 3 if not CI else 0`). Trailing punctuation of the old line is no word.
  In two more cases, prose also keeps the plain rule that a negation anywhere counts: an old line with no word (`}`), and a
  new line with a comment opener (`#`, `//`, `--`, `/*`) that the old line lacks, since the old words may
  sit inside a comment.
- A stale value put back is a reversal, never a rewrite. A similar line excuses a drop only when it
  differs from both the lost line and the base line, and its operators and negation match the lost line.
  Numbers may differ only when both sides changed the base line (a third value).

**Unknown is red in CI.** No upstream, a shallow clone, an old git, or a
failed git read prints UNKNOWN. The exit codes of `lint/check_silent_undo.py`:

- 0: no finding, or an UNKNOWN with no finding on a plain run.
- 1: a finding, also when the read then turned UNKNOWN.
- 2: an UNKNOWN with no finding, with env `CI` or `--strict` (ci-unknown-is-red). 2 is the repo's code for a read
  that could not run, so CI is red and a named `ci-job --step` run, the merge tool's ready row among them, reads
  `unknown`, never `fail` (`named_state` in `bin/ci-job`; case
  `test_a_silent_undo_ready_row_on_a_shallow_clone_reads_unknown_and_exits_two` in `lint/test_ci_job.py`).
  A `--lint` run reads any nonzero exit of the step as FAIL. A ready row that the merge tool reads from CI
  has a limit, stated in the docstring of `draft_ready_rows` in `merge/merge_host.py`.

`actions/silent-undo/check.sh` exits 2 when it stands in no git checkout or cannot fetch the base
(case `unreadable-base-red` in `actions/silent-undo/test_action.sh`), so a named run of the action reads
`unknown`, never `fail`.

`merge.py` refuses on unknown, because its merge cannot be taken back. No flag lifts it (owner ruling,
00:36 CST Dec 23, 2026, option "a) Remove both"): git older than 2.38, a shallow clone the tool could not deepen,
and a failed git read each refuse, also in the dropped-lane check. The tool deepens a shallow clone itself before
it runs the check. An octopus merge is read pairwise. The refusal names the remedy: update git, or fix the read.

A reason flag's reason (`--base-red-ok`, decision `no-merge-onto-red-main`) lands in the merge commit as
`Reason flag: <flag>: <reason>`. The tool refuses a reason that holds a closing form, which would close an issue.

## Push guard

Rule `drops-lines-trailer` in `hooks/guard.py` refuses a `git push` whose unsent commits, or a commit made earlier in the same call, hold a line that starts `Drops-lines:` that git does not read as a trailer. Its reader is `octopus_push_hit` in `hooks/guard_merge.py` (decision `octopus-push-refused`), which reads the push range once for both rules. The hint wording and the trailer reads come from `lint/check_silent_undo.py` (`hint_line`, `unread_paths`, `read_message`), so the guard restates none of them.

- The mistake: a lane puts `Drops-lines: <path> -- <reason>` outside the last paragraph of a commit message, or in a last paragraph that holds prose too (PR 3988, merge commit 5a4dc23f81). Git reads no trailer, so the line excuses nothing, and the check above fails in CI.
- The harm: the lane pays a fix round and a ready run. The hint already names the fault, but only after a pull request exists.
- The exemption: a misplaced path is not refused when a parsed `Drops-lines` trailer elsewhere in the unsent range or the same call already names it. So the fix is one empty commit whose message ends in a clean trailer block. Paths are matched, not line text, so a trailer folded onto a continuation line stays matched. A misplaced line with no `<path> -- <reason>` shape names no path and is never exempt.
- The refusal embeds the hint line and names no rewrite of a pushed commit. A line with a path gets the empty-commit fix. A line with no `<path> -- <reason>` shape gets a different fix: reword the unpushed message so no line starts with `Drops-lines:`, since an empty commit cannot excuse it. A range with both kinds names both fixes.
- Not judged: a dry run, a deletion, a push to `main` or `master` (rule `force-push` speaks), a commit whose message the guard cannot read (`-F`, `-C`, `--fixup`, an editor, a `$` substitution with no heredoc body, a PowerShell here-string), and a commit made before a step that may move HEAD. When the guard cannot read a commit of the same call, only that commit goes unjudged, and it is never refused. Of the steps before a push, only `git commit` is read: `git merge -m "<Drops-lines>" origin/main && git push` goes unjudged, and any step between a commit and the push other than `git add`, `git status`, `git diff`, `git log`, `git show`, `cd`, `mkdir`, `true`, `false` or a plain `VAR=value` (a `merge` or an `echo`, say) clears the commits before it. A dry run clears nothing: the commits of the call wait for the next real push. A failed read of the amended tip's sha leaves the push unjudged, never refused. An `--amend` with no `-m` keeps the commit's own message, and that message is read only while the amended tip is in the unsent range. When the tip already sits on a remote ref (pushed earlier, to another branch say) and the amend sets no `-m`, the push is unjudged. So a misplaced line that an unread `-F` commit put there stays through such an amend and a push to a second ref.
- Known false alarm 1: prose that starts a line with `Drops-lines:` is refused, because the reader cannot tell prose from a lane's line (commit df5c219ac6).
- Known false alarm 2: a trailer in the PR body that excuses a finding is invisible to a push, which sees commits only.
- Known false alarm 3: the path exemption reads only the unsent range, while CI reads the whole PR range (`check_silent_undo.py`). A path that an already-pushed commit of the PR names is excused in CI and refused here.
- The measure: 65 of 946 `Drops-lines` commits on main since Oct 1 are unread by git (a later `rev-list --count --grep` read gives 948). 47 of those 65 are later named by a parsed trailer elsewhere. How many refusals would be harmless: unmeasured.
- Cost: `octopus_push_hit` reads one `git log -z` per pushed ref, in place of the `git rev-list` it read before, so a clean push adds no process. A message of the same call that holds a key line adds one `git interpret-trailers`, and an amend in the call adds one `git rev-parse` of the pushed tip only when a message or an unsent commit holds a `Drops-lines` word, since the function returns before that read otherwise. A hit from the range adds the one `git fetch` that rule `octopus-push` already adds, and a hit from a same-call message adds none. Its time is unmeasured.

Kind: process
Home: lint/check_silent_undo.py
