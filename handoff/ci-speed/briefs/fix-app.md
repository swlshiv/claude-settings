# Fix the round 1 findings of lane/fair-app-rows

Read common.md, then Part A of fair-rest.md. Round 1 was a FAIL at 40a2e18807b6c2bf54b0bdd9c7b88da97fcf4732. Keep the lane's earlier commits: a3c73dbffb (tests) and 40a2e18807 (build). All in `lint/compliance_probes.py` unless said.

## F4 first: merge origin/main

skills/compliance-check/probes.md clashes (main's new `ui copy` row). Keep both rows. The first agent that works on this brief does the merge and pushes it.

## F1, blocks: a condition that was not read counts as "it runs"

`ready_scripts` (near line 1218), with `CiWorkflow.runs` and `ci_eval`. A job or step whose `if:` cannot be read counts as running on a ready pull request, so a compile and a package test that never run on a pull request still pass `ci checks`. Each of these on the Mac job of the gold iOS fixture gives a pass today and must not:

- `github.ref == 'refs/heads/main'`
- `github.event_name == 'push' && github.ref == 'refs/heads/main'`
- `github.event.pull_request.merged == true`
- a `>-` block that holds `github.event_name == 'push'`
- a label test through `join(...)`

Split two states that are one today. "Readable, and it depends on an output" still counts as running (the gold `needs.scope.outputs.macos`). "A form that was not read" never satisfies the item: when no other run satisfies it, the item is `unknown` and names the job. Read `github.ref == 'refs/heads/<branch>'` and `github.event.pull_request.merged` as false on a ready pull request, so the first three are gaps.

## F2, small: an unread matrix command

`run: ${{ matrix.cmd }}` with `cmd: [make app-build]` gives a gap. A `run:` whose command position keeps an unexpanded `${{ ... }}` counts as unread: the item is `unknown`, never a gap. When the matrix list is plain values, reading them is better still.

## F3, small: a variable that cannot be resolved

`ship path` (near line 1536): `SHIP ?= $(shell command -v ios-ship || echo ...)` then `$(SHIP) install`, or a variable set in an included file, gives a gap. A recipe whose tool is a variable that the reader cannot resolve is `unknown`. Unresolved means `$(shell ...)`, or set nowhere in a Makefile that has an `include`.

## F5, small

- The module docstring (near lines 25 and 40) must say that lanecap, playwright and ios give `unknown` for one file that cannot be read.
- `probe_playwright` reads every file under .devcontainer. Skip a file that is not text (a tracked PNG), and keep `unknown` for a text file that cannot be read.

## Proof

- Red cases for F1 (each of the five forms, and the gold output form as the control), F2, F3 and the PNG of F5, in classes Ios and Playwright.
- `design`, `ios`, `lanecap`, `playwright` and `excel` on the six child clones: the same lines as at 40a2e18807, apart from main's new `ui copy` row. No true gap may turn into a pass.
