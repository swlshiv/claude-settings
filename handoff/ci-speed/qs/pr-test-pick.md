The test-pick check asks whether each changed file of a repo names the tests that can catch a mistake in it. On the child repos it named files that no change there could ever clear.

- **Swift, web and shell tests count.** The profiles of mailaudit, home, degen and ios-adblock now know the tests that their CI runs on a Mac or in a browser. Such a part is marked `pick_only`: it covers a file for this check, and nothing else runs it. The mutation report, the known-defect replay and the edited-tests action leave it out by name, so none of them claims a catch it did not make.
- **Files that need no test** are not named: a `.gitignore`, a lock file, a mockup. A real source file beside them still is.
- **Each question is asked once.** The stored test runs share the answers of the main check, at most one question per core, and a stopped run leaves no process behind.
- **The report holds report lines only.** A slow picker's "still running" line stays out of it.
- Lock file names have one home, which the copy check reads too.

`no-rule` lines over the newest 20 changes, before and after:

| Repo | Before | After |
| --- | --- | --- |
| mailaudit | 84 | 54 |
| degen | 29 | 11 |
| home | 6 | 6 |
| ios-adblock | 2 | 2 |
| q_max | 0 | 0 |

What is left is true: the repo's own picker names no test for the file.

The check on banchi is still slow. Its picker reads the whole repository again for each file, about 24 s of CPU each time. That is fixed in banchi, not here.

The decision on a strict run now also holds the owner's ruling, in reported words, that the skills ensure each repo's tests are split and mapped.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
