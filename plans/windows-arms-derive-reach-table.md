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

## Required tools per platform: the home already exists (Mac lane relay, 13:35 to 13:38 CST Dec 6; an agent's read of main and PRs, not verified by triage)

The owner, 13:35 CST, typed in the Mac lane's chat on Windows' read: "this is a gigantic gap and there are certianly recorded plans either on the repo or local to this mac or in transcripts on windows/mac + open/draft/closed PRs about this as a concept and for every repo (as it defines pins for everything) and it's probably in the glossary too."

- Home: docs/decisions/tool-pins.md (decided 2026-11-25; the list lives in `.tool-versions`). The checker lint/check_tool_pins.py merged in PR 3930 (2026-11-26): a missing tool prints unknown and exits 1. It is wired into no CI job, session start or setup on main. `.tool-versions` on main holds only python 3.15 and git 2.56. Open wiring: draft PR 3968 (tool-pins-wiring: checks, checks-macos, checks-windows and lane lint; round 3 net value positive; steps tool-pins-wiring and pr-3968-tool-pins-run-the), draft PR 3975 (tool-alignment-before-ready: session start and the ready mark, pinned tools only), open PR 3982 (split-off of 3968). Debt docs/debts/gh-version-unpinned.md closes when a gh line lands in `.tool-versions`. Neither glossary has an entry for tool pins or required tools.
- So this step extends tool-pins (one home); it adds no second list and files no new concept. Still missing there: a list naming jq, gh, node, npm, pipx, bash and pwsh; a per-platform install method; the probe wired into setup; a lint refusing a skip for a required tool.
- Windows' read of origin/main (mail f0039becec6a, 13:29 CST, file:line from Windows, not re-read by triage): no single required-tools list; CI installs only python (checks.yml:224-226, :2348, :3112; .tool-versions:4), pipx on Linux (checks.yml:257), npm ci on Linux (checks.yml:239); node, gh, jq, git and bash come from the runner image, unchecked; install.sh and install.ps1 only warn (install.ps1:972-998, install.sh:1288-1311, :1374-1409); nothing installs jq or gh. Quiet skips: 26 jq skips (hooks/test_install_src.sh:86, :7759-7760), 12 "no python3" skips (merge/test_install_from_main.sh), actions/code-check/test_action.py:41-44, bin/ci-job:637-638 and :695-697 (a missing tool reads unknown, not red); no guard on node (hooks/test_mutate_js.py:35) or pwsh (hooks/test_guard_load_os.py:75); asserts of non-zero exit pass on 127. Hand lists: docs/debts/linux-leg-false-reds-setup.md:3-11 and .github/scripts/touched-tests.py:112-119.
- Windows' sketch (not built; to fit into tool-pins): one file lists each required tool per platform (linux-ci, windows-ci, macos-ci, windows-pc, mac) with a minimum version, a per-user install and a probe, beside install.sh and install.ps1; installers install per user or stop loudly; one CI first step probes the same list and fails red; a `shutil.which` skip or a 127 pass on a listed tool becomes a lint finding; `only_on` or a marker skip stays only for a tool that cannot exist on that platform, with its reason; the 26 jq skips, 12 python3 skips and the ci-job unknown fold into the probe.
- jq 1.8.2 was installed on the Windows PC by winget on the owner's 13:18 CST yes (Windows mail d394b8200598, relayed; step winget-accept-flag-needs-ask).
- Does PR 3968 or 3975 merge first? Triage's reading, unchecked: yes for 3968. The probe and the lint both read the list, and 3968 is the wiring that makes the list run in CI; a list built before it would sit unread, as `.tool-versions` does today. Whether 3968's round 3 pass still holds on current main is unread. The Mac lane's Explore asked Windows for its own search (mail 9498d8c3e368); its hits are not in yet.

## The Coordinator's prior-work sweep on required tools (Explore, 13:44 CST Dec 6; file /private/tmp/claude-501/s/964308915166/scratchpad/tools/prior-work-sweep.md; not verified by triage)

The step remolds decision tool-pins into the one home, per ruling own-missing-tool-not-a-thing (the Coordinator's ask). The big rocks:
- No record lists the required tools per platform or how each is installed; winget and brew appear in no PR title, decision, debt or note. No record covers pwsh or bash as required tools. The current zizmor pin is unknown (actions/zizmor/run.sh:13 not read; PR 153 pinned 1.30.1).
- No rule covers a missing tool across the board; each script picks its own outcome: skip, unknown, 127, refuse or fail. Examples: bin/ci-job:637-638 (unknown), bin/ios-ship:205 (refuses on missing jq), install.sh:1288-1311 (jq missing: settings written without the refresh hook), install.sh:1394-1406 (pipx failure only warns), bin/claude-janitor:5-7 (exit 127), bin/rm:50 (runs the real rm unjudged), bin/shoot:151-157 (one-line failure), merge/merge.py:9766 and :9779 (gh that cannot start reads unknown).
- Contradiction: decision guard-hooks-fail-closed (missing Python exits 2 and refuses) against README.md:285-288 (missing Python: the hooks exit silently and the machine "runs without the guards").
- Related homes: decisions tool-pins, hook-if-filters (docs/decisions/hook-if-filters.md:149: 127 does not refuse; a 2026-10-21 probe, not re-run), page-check-at-export (docs/decisions/page-check-at-export.md:13: no node gives `checks unknown`), one-browser-setup-no-apt; debts gh-version-unpinned, cloud-pipx-pep668 (docs/debts/notes.md:672), touched-tests-ps1-skipped-in-pass (docs/debts/notes.md:2033); note pipx-found-on-windows-path; merged PRs 771, 1297, 2371, 3876, 4162, 153, 122, 580, 128.
- Transcripts: 40 files matched, the cap of the search (2026-09-11 to 2026-11-29); none read. No roadmap step lists required tools.

## The large part

Moving the 87 + 13 + 25 call sites to the marker (Windows' count, not re-measured by triage) is the large part. The builder plans it before the first change.
