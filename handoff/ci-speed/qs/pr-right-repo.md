The Stop hook asks a session to set a check-in while one of its pull requests waits on CI. It kept only the pull request's number and dropped the repository. So after a merge in one repo, a push in another repo made it ask for the old, merged pull request again, sometimes under the wrong repo's name. The local banchi session lost several turns to it on Dec 26.

- **A wait now belongs to one repository.** A push, a merge or a close in another repo no longer opens it, ties to it or closes it.
- **It reads the pull request once before it blocks.** A merged or closed one is dropped, and the hook looks for the next real wait behind it.
- **A check-in that names the pull request counts,** also when a guessed push came after it.
- **A failed read keeps the ask** and says that the state is unknown. The ask now names the repository or folder.

**Cost:** one read of GitHub for each Stop that would block; none for a Stop that would not.

**Limits:** a pull request that a tool call opened without showing its folder can still be guessed for an unrelated push. A check-in whose text holds the same small number as a bare number can cover a wait.

**Tests:** 8 new cases and more in 3 of them for the review's findings, red before and green after. The reviewer ran the whole Stop suite on the head: 415 cases, 0 failed. Seven planted faults each turn a named case red.

Rules checked: ci-wait-reads-run-status — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
