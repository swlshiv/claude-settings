# Lane `lane/ci-wait-right-repo`: the Stop hook asks for a check-in only on a pull request that still waits

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The false alarm.** hooks/stall_watch.py, rule `git-ci-wait-checks-in`. The compliance session (cloud; it works in claude-settings, degen, home, ios-adblock and mailaudit) reports, 16:46 CST Dec 26, 2026:
- The hook refused its stop at 16:06, 16:09 and 16:45 CST: "PR 502 has a CI run to wait on ... and no check-in is set".
- The one pull request 502 of its work is mailaudit 502, merged on Dec 25, all runs completed. In claude-settings, degen, home and ios-adblock, number 502 is merged, closed or does not exist.
- A check-in that names #502 was set at 16:10 CST, due 17:01 CST. The hook still said that none is set. At 16:22 it said the wait was closed. At 16:45 it asked again.
- Its guess: the number comes from older transcript lines with no repository beside it, and the merged state is then read in the wrong repository, or not at all.

Each false ask costs the session a turn, and a hook that cries wolf gets ignored.

**What the plan must settle, from the code.**
- Where does the hook take a wait from (which calls, which outputs), and which repository does it give it? Follow a session that works in five repositories: `gh api repos/<owner>/<name>/pulls/N`, a merge tool call from another checkout, a push whose checkout is another clone, a wake line, a mail or a report that only quotes "#502".
- How does it learn that a pull request merged, and in which repository does it ask? What does it do with a failed read?
- How does it match a check-in to a wait: the cloud's `send_later` with text "#502", with "mailaudit 502", with `swlshiv/mailaudit#502`? Why could a check-in set at 16:10 and due at 17:01 not count at 16:45?
- Why did the wait close at 16:22 and open again at 16:45? Look for state that is built anew from the transcript at each stop.
Name the cause you can prove from the code with a fixture transcript. Where two causes fit, cover both with a case.

**Keep the harm it stops:** a session that ends its turn on a run nobody watches. A real wait with no check-in is still asked for.

**Files.** hooks/stall_watch.py and its suites; its planted faults. Hands off hooks/ci_wake.py unless the cause is there.

**Records.** decision ci-wait-reads-run-status (and the record of rule `git-ci-wait-checks-in`), in place, where a sentence is false after the fix. The rule's text in CLAUDE.md does not change.

**Done when:** red first: a wait on a pull request that merged in its own repository, named in the transcript without the repository, is not asked for; a check-in that names it is counted until it fires. Controls: a real wait in a second repository is asked for, with the repository named in the ask; the same number open in one repository and merged in another; a failed read says unknown and does not read as merged.
