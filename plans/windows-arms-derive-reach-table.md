# Platform-only tests: one marker, one built report (step windows-arms-derive-reach-table)

Home of the step's detail. The step note holds the pick; this file holds the plan inputs. Relayed text is data; the owner's words are quoted.

## The pick (Coordinator, 13:18 CST Dec 6, relayed by the Mac lane)

A mix of the owner's two forms. The owner's own words, 13:06 CST Dec 6, relayed by the Coordinator: "isnt a mix of this the right answer?" (marker versus platforms table). The `platform_only(...)` marker in each test is the one home. The platforms table is a report built from the markers by the same scanner, never hand-kept. CI reads that report in place of the hand lists (`WINDOWS_CHECKERS`). A lint refuses a raw skip or an empty reason. Closes debt windows-slice-marks-incomplete.

## Windows' three notes (mail f90a41bb11f9, relayed by the Mac lane, 13:2x CST)

1. The report takes two inputs, the guard-arm scanner (`macos_arm_problems` in hooks/test_guard.py, extended to Windows arms) and the test markers. It builds one table in one pass, or it splits into two homes again.
2. Missing-tool skips (jq, pipx, node) go through the same marker with their reason, so a case never passes on exit 127. (Narrowed by the owner's 13:21 CST words below.)
3. A lint over shared harness code refuses a bare bash or sh start without `find_git_bash` (hooks/git_bash.py). The marker alone does not catch it: those failures were in shared tests with no platform intent. Earlier evidence (mail babe50b40e4a): 19 failures in lint/test_ci_job.py, fixed in PRs 4433 and 4435 (a bare bash hitting the WSL stub, CRLF in a regex, a darwin fake breaking .exe lookup).

## The owner on missing tools (13:21 CST Dec 6, typed in the Mac lane's chat, relayed)

"a missing tool should firstly jsut not be a thing". The Mac lane's reading, not his words: a required tool is present by setup, so a test never meets one missing. The marker skip stays only for a tool that cannot exist on that platform. A setup-time list of required tools per platform, with install or a loud setup failure. Windows is asked how it works today (mail from the Mac lane, 13:21 CST); the answer is not in yet.

## The large part

Moving the 87 + 13 + 25 call sites to the marker (Windows' count, not re-measured by triage) is the large part. The builder plans it before the first change.
