# Lane `lane/child-tool-versions`: the strict run compares a child's tool versions with its CI

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**Why.** Hole 42 of /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md, debt docs/debts/child-tool-versions.md. The owner, 14:57 CST Dec 26, 2026: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". Decisions tool-pins and ci-pins-newest-interpreter, and step 7 of skill ci-hygiene: a repo states each tool's version once, CI matches it, and CI pins the newest Python unless a record says why. Nothing reads it in a child.

**The work.** A strict read, in the group where it fits best (say which in the plan, and whether it is a lag item or a gap):
1. The versions a repo states: `.tool-versions`, and the other single homes that the two decisions name (`.python-version`, `.nvmrc`, `engines`, a setup action's `*-version-file`). Two homes that disagree is a finding.
2. The versions its workflows set (`python-version`, `node-version`, `go-version` and the like, a list or a matrix too, and `*-version-file`). A literal that differs from the home, or a literal with no home, is a finding with the edit that clears it.
3. Python older than the newest that this repo's own CI pins, with no record that says why. Read "the newest" from this repo's own pin, never from a number written into the check, and never from the network.

**Known hit:** home .github/workflows/checks.yml lines 108, 154 and 227 and lane-touched-tests.yml:35 use Python 3.12, with no `.tool-versions` and no record. Judge the other five clones.

**A repo with a reason** (a runtime that the product ships on, such as a Home Assistant or a device version) states it in its own record or a comment on the pin's line. Say in the plan which form the probe reads, from what the decisions say today. No allow entry in the shared tool for one repo.

**Files.** lint/compliance_probes.py: a new function and one line each in `GROUPS`, the docstring list and the usage if it is a new group; touch no neighbour line. New cases in their own class of lint/test_compliance_probes.py. Reuse a YAML or workflow reader that the file has; no second one.

**Records.** Rewrite the debt in place so that its Retire line names that one test class; keep its Holes line; do not delete it. ci-hygiene step 7 ("no CI job checks this yet") and the group table of compliance-check where a sentence becomes false.

**Cost.** Reads of tracked files inside the strict run. No network, no process beyond git ls-files.

**Done when:** each breach is red first; controls pass (a version file read by the setup action, a matrix that holds the home version beside others with a comment, a repo with no such tool, a workflow_dispatch input as version); the read runs on the six child clones and the report lists each hit with its judgement.
