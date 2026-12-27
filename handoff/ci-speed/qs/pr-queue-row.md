The merge queue row of the compliance check could not read a step that runs only when it is needed, so a good repo stayed `unknown`. One of our own CI templates also skipped tests in silence.

- **`queue-ready` reads more steps.** Three kinds of step no longer read as `unknown`:
  - a step that a scope job narrows, when an empty or `true` answer runs it. The pass line says that the script itself is not read.
  - a step that one leg of a literal matrix runs.
  - a step for a push only, when nothing reads its outputs.
- **A new question for the reader** in skill ci-hygiene: does the scope script turn everything on when it cannot read the diff? No check can tell.
- **Our template 3a.** A `grep` with a missing or invalid pattern file set `slow=false`, so the slow check was skipped. Now only "no match" does that.
- **Lane lint.** When its test selector crashes part way, the failures it already found stay failures. Before, they turned into an `unknown` that a reason could lift. The lines on other workflows now print near the top.
- **Job keys** with quotes or a trailing comment are read in `bin/ci-job` and in lane lint.
- **The exceptions list** refuses a grant without quoted words and a time, and refuses `paths` on a row that has none.

Tried on six child repos, before and after: two `unknown` lines of mailaudit are gone, and the five others read the same. A child with a scorecard gets one new `unknown - no reading` until someone reads the new question.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
