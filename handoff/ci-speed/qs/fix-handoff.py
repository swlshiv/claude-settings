p = '/root/.claude/handoffs/29cebc79-fe29-5069-be46-6547e6361bc4.md'
s = open(p).read()


def r(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)


def line(start, b):
    global s
    assert s.count(start) == 1, (s.count(start), start[:60])
    i = s.index(start)
    j = s.index("\n", i)
    s = s[:i] + b + s[j:]


line("- The merge queue was blocked at 22:35 CST by #5799", "- The merge queue was blocked until 22:37 CST by #5799 (another session's override change: `frozen_write_hit` in hooks/guard_frozen.py grew with the length squared). It is a draft again, its session session_01MVD32MgSqMjfNMABMHAcEa was mailed (b4d786fad478), and the queue restarted with #5788 first.")
r("in the queue since 21:57 CST behind #5799. Its run 51720816815 fails for the cause above, not its own. If GitHub drops it, re-queue it.", "at the head of the queue, run 51725732571 since 22:37 CST (its first run `51720816815` failed for the cause above and was cancelled).")
r("marked ready 22:28 CST. On its green ready run: record the step, then `merge 5824 --confirm --head <sha>`. It goes before #5818.", "its ready run green, step recorded, `--confirm` running since 22:42 CST (task basskbwn6). Once MERGED: the after-merge steps. It goes before #5818.")
r("draft, head d82c88c10aff2db24460201018fc25aba3727dd8, fix check PASS, record posted.", "draft, head d82c88c10aff2db24460201018fc25aba3727dd8, fix check PASS, record posted, draft run green.")
r("- Merged on Dec 24 with after-merge steps done: 5704, #5705, #5721, 5742, #5748, #5752, 5793, 5789, 5801, 5810.", "- Merged on Dec 24 with after-merge steps done: #5704, #5705, #5721, #5742, #5748, #5752, #5793, #5789 (lane:lane-lint-names-unrun, a lane lint pass names what it did not run), #5801 (lane:fair-rows-first, the first fair rows), #5810 (lane:named-exceptions, the reader of the exceptions list, which replaced the closed lane:strict-exceptions).")
line("- Mail `0e8d188104aa` from the compliance session", "- Mail `0e8d188104aa` answered 22:41 CST (cf71fcc6eee0, qs/mail-5823.md): swlshiv/ios-adblock#220 is clear; claude-settings #5823 (lane/picker-all-line) is blocked by one thing: q_max's picker prints `all: ` lines beside its own capped list, so an `all:` line may widen only when no suite is named beside it.")
r("(bzcwv8c07)", "(b02e70ng4)")
r("3. Small leftover: bin/ci-job", "3. The CI watcher reads a merge call's folder from `-C` or `--repo-dir` only, not from a `cd` ahead of it (hooks/ci_wake.py merge_ready_calls, mail 93e6d5b0bfdb, qs/leftovers.md): a small lane once #5788 is on main. Small leftover, handed to the compliance session's lane/lint-reads-runner-choice: bin/ci-job")
r("1. Answer the mail above, then land #5788, #5824 and #5818.", "1. Land #5788, #5824 and #5818.")
open(p, 'w').write(s)
print(round(len(s.encode()) / 3.5), 'tokens')
