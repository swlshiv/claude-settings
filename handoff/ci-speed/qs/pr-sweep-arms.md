The janitor's planted-fault test holds the merge queue: in five of the last six full queue runs it was the longest or second longest job, up to 24.5 minutes on Windows. This change splits the five test cases that cost the most.

**Why they cost so much.** Each planted fault runs the one test case that its row names. Three cases were loops of many arms in one repository, where each later sweep judged all the earlier trees again. One of them takes 144 s on Windows, and six faults each ran it whole. Those three cases are more than half of all the time the faults take there (run 51997011276).

**What changes.**
- Each arm is now a test of its own, with its own repository. 59 arms before, the same 59 after.
- Each fault runs only the arm that catches it. All 32 re-pointed faults are still caught.
- One arm's check is now real: it looked for "recently-active" in a line that also held a folder of that name, so a wrong reason passed. The folder has another name now.
- Two comments that said how many CI jobs share the suite are corrected.

Here on Linux the slowest case went from 43.5 s to about 7 s for all its arms together. The time on Windows is not measured yet: the next full queue runs show it.

Tests and planted-fault rows only. No product code.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
