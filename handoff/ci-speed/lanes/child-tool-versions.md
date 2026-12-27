# Lane child-tool-versions: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### plan
POINT: buildable, with no false alarm found on the six clones. New strict group `tool-versions`. One sentence of decision tool-pins must change in the same branch. Read at origin/main 1b8658fd29 (CP = lint/compliance_probes.py).

## Premises
1. Nothing reads this in a child. HOLDS (ci-hygiene SKILL.md:148-150; no version read in CP).
2. The two decisions name `.python-version`, `.nvmrc`, `engines` as homes. FAILS. They name only root `.tool-versions`. But ci-hygiene snippets.md:268 and :740 tell children to use `node-version-file: .nvmrc`, and q_max does. Pick: accept them, and write that in tool-pins.
3. `engines` is a home. FAILS in part: a range is a floor. It is compared with the home, never a home by itself.
4. "This repo's own pin" is claude-settings' `.tool-versions` (python 3.15). HOLDS as I read the brief. It CONFLICTS with tool-pins, "No repo compares its pins with another repo" (the consultant's reading, not the owner's words). The owner said that 3.15 is not forced, and that an older pin needs "an explicit carve out". So older-with-a-reason passes and older-in-silence is a gap. His 14:57 CST Dec 26 yes to the list covers hole 42.
5. A form for the reason exists. FAILS: neither decision gives one. Pick: a comment `pinned: <reason>`, read by the existing `LAG_STATED` (CP:5076). No owner's grant needed; the decision asks only for a reason. Not the loose `LAG_WHY`+`LAG_REASON`: banchi checks.yml:229 ("pinned for", "so lint") would pass by accident. A reason only in a record is not read; the gap line says where to put it. A plain file search found no such record in the six.
6. Home hits at :108, :154, :227 and lane-touched-tests.yml:35. UNKNOWN: the clone /home/user/home has 3.12 at checks.yml:121 and :164, and no lane-touched-tests.yml. The breach itself HOLDS.
7. A workflow reader exists. HOLDS: `lag_code_line` 5085, `lag_step_start` 5134, `ci_env` 4290 (CP); `step_value`, `step_inputs`, `ci_list` (lint/workflow_steps.py); `parse`, `matches` (lint/check_tool_pins.py).

## Why a new group
`lag` prints at every session start (hooks/child_start.py:86), which adds cost there. `ci` ends n/a with no workflow, so two homes that disagree would hide, and other lanes edit it. Each finding is a `gap`, so a strict miss. It is no lag item.

## Acts, in order
**1. Tests first** (P2, P3, P12 of decision test-practices). lint/test_compliance_probes.py, new class `ChildToolVersions` after `ChildLag`; reuse `Repo` and `in_process`. A missing group is a usage error, not a red (P3). So first add a stub `probe_tool_versions` that prints `in shape`, then record the red run on it.

**2. Build.** CP only:
- Docstring usage line, one paragraph, one own line in `GROUPS`: `"tool-versions": probe_tool_versions,`.
- `version_homes(root, files)`: {tool: [(version, file, line, reason)]}. `.tool-versions` through `check_tool_pins.parse` (`nodejs` reads as node, `golang` as go); `.python-version`; `.nvmrc` (leading `v` dropped). Root files only.
- `engines_fault(spec, pin)`: compares at the shorter precision, so pin 22 meets `>=22.18`. Reads space-separated `>= > < <= ^ ~`, a bare version, and `||`. Another form is unknown.
- `version_uses(root, rel)`: for each `uses:` whose action ends in `setup-<tool>`, in workflows and tracked action files. Finds the step with `lag_step_start`, moves it to column 6, reads `step_inputs` for `<tool>-version` and `<tool>-version-file`. No tool list. A `uses:` inside a `run:` text is skipped. Resolves a literal, a multi-line value, `${{ matrix.K }}` (list or include legs) and `${{ env.K }}`. A lone `${{ inputs.K }}` or `${{ github.event.inputs.K }}` passes. Any other expression is unknown.
- `version_reason(rows, at)`: comment on the line, directly above it, or above its step. For a home, on the line above the pin, or at a `-version-file` line that reads it.
- `probe_tool_versions(root)`: one item per tool, value and fault, with all its places, so ten copies make one miss. A literal passes when `matches(home, literal)`. Newest: `parse` of the parent's `.tool-versions` through `HERE`; compares numbers at the shorter precision; judges the home, or the literals when there is no home. Python only.
No git call beyond `tracked`, no network, no process, no file written.

**3. Records.**
- docs/debts/child-tool-versions.md: Retire becomes "The class `ChildToolVersions` in `lint/test_compliance_probes.py` shows each breach red." Keep Holes.
- tool-pins: replace the premise 4 sentence with "No repo must hold another repo's value. A strict run uses claude-settings' python pin only to ask an older child for its reason." Add: the native homes; the comment form; the strict read is built.
- ci-pins-newest-interpreter: the carve-out is a comment `pinned: <reason>` at the pin.
- ci-hygiene SKILL.md:149-150: "No CI job checks this yet" becomes "The strict run's `tool-versions` group reads a child's homes and workflows. No CI job compares the machine's tools yet."
- compliance-check SKILL.md: step 2 list and both step 4 lists; probes.md: a "Tool versions" section.

**4. Run on the six clones**, read-only, and report each hit.

## Exact answer texts
Group: `tool-versions: in shape` (exit 0) | `out` (1) | `unknown` (2, no gap) | `n/a - no version file and no setup step` (0).
Items (two leading spaces):
- `python: pass - 3.14 in .tool-versions, and each setup step matches it`
- `python: pass - 3.12 is older than 3.15, with its reason (.tool-versions:2)`
- `node homes: gap - .nvmrc says 22 and .tool-versions says 26 - keep one: delete the other, or make them equal`
- `node homes: gap - package.json engines ">=24" does not allow 22 of .nvmrc - change one of them`
- `python home: gap - CI sets 3.12 and no file states it - add the line "python 3.12" to a root .tool-versions, and give each step python-version-file: .tool-versions (.github/workflows/checks.yml:121, .github/workflows/checks.yml:164)`
- `python in CI: gap - 3.13 differs from 3.14 of .tool-versions - use python-version-file: .tool-versions, or put a comment "pinned: <reason>" on that line or above it (<places>)`
- `python newest: gap - 3.12 is older than 3.15, the python that claude-settings pins, and no reason is stated - move to the newest that passes, or put a comment "pinned: <reason>" on the line above the pin (<places>)`
- `.tool-versions: gap - <parse's message, path made relative>`
- `.nvmrc: gap - it holds no version - write one, such as 22`
- `<file>: unknown - cannot be read as UTF-8`
- `node in CI: unknown - the version is an expression that is not read - state it in a version file and use node-version-file (<place>)`
- `node in CI: unknown - its step or its with: is not read (<place>)`
- `node in CI: unknown - it reads app/.nvmrc, which is no tracked file (<place>)`
- `python newest: unknown - claude-settings' own python pin cannot be read`
A reason clears a difference and an old version. It never clears "no file states it".

## Red cases (each asserts its item line and exit code)
1. Two homes disagree. 2. engines excludes the home. 3. Literal differs. 4. Literal with no home. 5. Matrix value differs, no comment (flow list, `- x` list, include leg). 6. `env:` literal differs. 7. Flow `with: {node-version: "22"}` differs. 8. Local composite action differs. 9. Python older, no reason, in a home and in a literal. 10. `pinned:` with no word after it. 11. banchi's real comment: still a gap. 12. Empty `.tool-versions` and empty `.nvmrc`. 13. One strict run: two misses for case 4 plus case 9.
Unknown: non-UTF-8 home; non-UTF-8 workflow; `fromJSON` matrix; untracked version file; `- {uses: ...}` step.
The newest case patches the parent pin in a fixture `HERE`, so no test holds 3.15; a second pin value proves that the number is read.

## Controls that pass
Version file read by the setup action; literal equal to the home; 3.15.2 under home 3.15; matrix with the home beside others and a comment; dispatch input; no such tool (n/a); q_max's real pair (.nvmrc 22, `>=22.18`); older python with a reason; child newer than the parent; a commented-out version line; a version inside a `run:` text and inside a quoted `#`; a path with a space.

## Judged hits (checked-out files; * = origin/main count)
- home: python 3.12 no home (:121, :164), python old, node 22 no home (:100, :167). 3 true.
- banchi: python 3.12 no home (10*), python old, node 22 no home (11*). 3 true. Its comment says why not 3.9, never why not 3.15.
- mailaudit: node 22 no home (7*), true. On origin/main also python 3.14: no home and old, 2 true.
- degen: python 3.14 no home (6*), python 3.13 no home (phone.yml:31, :269), both old, node 26 no home. 5 true.
- q_max: node passes. Python 3.11 (checks.yml:705) no home, and old. 2 true.
- ios-adblock: n/a.
These are read by eye; act 4 confirms them.

## Proof per act
1: `bin/red-run` shows each case red on the stub, controls green. 2: `verdict python3 lint/test_compliance_probes.py ChildToolVersions`, then the whole file; one mutant per fault kind. 3: ste_lint, rule_audit, check_glossary. 4: six group lines equal the list above.

## Risks
- When the parent moves to 3.16, each child on 3.15 with no reason fails strict. That follows "Silence means newest".
- Merge clash in `GROUPS`, the usage list and probes.md: lanes child-file-rows-build and child-cite-rows-build add groups there. Use own lines.
- Not read, and say so in probes.md: a setup step with no version; the runner's own python3; an input's `default:`; Dockerfile, Makefile and `requires-python`; unquoted `3.10`, which YAML reads as 3.1.
- Early on I ran read-only git in the child clones; the guard later refused that, and I moved to plain file reads. A stray scratch write was also refused. Nothing changed.

For the coordinator to confirm (neither blocks): premise 2 (native homes) and premise 5 (comment form, no grant).

## Stage 2

### verdict
HOLDS WITH CHANGES

### changes
1. Correct premise 5 and the judged hits. The claim "no such record in the six" is false. /home/user/degen/requirements-phone.txt:1 says "Python 3.13 only: pymobiledevice3 11.50.3 needs sslpsk-pmd3 below 3.13, and this lock was compiled on 3.13 without it". /home/user/swlshiv/banchi/Makefile:85 says "3.12, owner's ruling 2026-09-28" (it names a ruling, not the technical reason). Keep the `pinned: <reason>` form. List degen 3.13 as "reason recorded, not in the form that is read", and banchi 3.12 as "ruling recorded, form not read". Do not call either one silent. State that the read is stricter than the brief's "no record that says why".
2. Print one no-home item per tool, not one per value. Degen would get two items, "add python 3.14" and "add python 3.13". Doing both puts two python lines in one file. `parse` in lint/check_tool_pins.py accepts that, and the repo then states two versions. The item names one value for the home and tells the other places to carry a `pinned:` comment. Add a red case with two literals and no home.
3. When a tool has no home, fold "older than newest" into that same item, or point its reason at the new home line. As planned, banchi is told to put a comment at each of 10 literals, and also to replace those literals with a version file. The second edit deletes the first.
4. Read `<tool>-version` and `<tool>-version-file` on any step's `with:`, and on a job-level `uses:` call, not only on an action that ends in `setup-<tool>`. As planned, `uses: ./.github/actions/x` with `python-version: "3.11"` passes: the caller is not read, and the action's lone `${{ inputs.K }}` passes. `astral-sh/setup-uv` with `python-version` also passes. Add one red case for each.
5. Define what a tracked `*-version-file` target outside the named root files means. The brief lists such a target as a home, but the plan reads root files only and gives an answer only for an untracked target. `python-version-file: server/.python-version` (3.11) beside a root 3.14 has no stated result, nor has `node-version-file: package.json`, `go.mod` or `pyproject.toml`. Compare a one-version file with the home. Print `unknown` for a form that is not read. Never pass in silence.
6. Define the version forms that `matches` cannot parse: `22.x`, `3.x`, `lts/*`, `latest`, a range in a literal, and an alias in `.nvmrc`. `VERSION.fullmatch` fails on them, so `matches` returns False, and `22.x` under home 22 would read as a gap. That is a false alarm. Read `N.x` at its stated precision. Print `unknown` for an alias or a range. Add controls.
7. Prove the printed edit before it ships. No file under .github, actions, bin, lint or hooks on origin/main uses a `*-version-file` input, so the parent has never run `python-version-file: .tool-versions`. Read the setup-python and setup-node source at the SHAs the children pin, with a comment line and two tools in the file. Whether it works is unknown to me.
8. Complete the records act. skills/ci-hygiene/SKILL.md:148 still says "once, in the root `.tool-versions`", and so does the first bullet of "What it means" in tool-pins; both conflict with accepting `.nvmrc`. skills/ci-hygiene/snippets.md near :388-:390 and :413 tells a child to write a literal version. Point those at the version file, or say the literal must equal the home.
9. Run act 4 on current origin/main trees, not the stale checkouts. The plan itself says mailaudit has two more hits on origin/main, and home's line numbers differ from the brief's. "Six group lines equal the list above" would prove the stale trees only.
10. Correct the red-run claim. A stub that prints only `in shape` cannot leave the controls green when they assert an exact `pass` or `n/a` line. Say which controls are red on the stub, or have them assert only that no gap or unknown prints.

### why
Read at origin/main 1b8658fd29. The input held one extra part: the closing note on what the coordinator should confirm. I judged the plan without it.

The plan reaches the outcome. The changes fix one false premise, two edits that conflict, and several silent passes or false alarms.

Premises:
- 1 holds. ci-hygiene SKILL.md:148-150 says no CI job checks this.
- 2 (it fails) is right. The two decisions name only root `.tool-versions`; snippets.md:268 and :740 use `.nvmrc`.
- 3 holds. q_max has `.nvmrc` 22 and engines `>=22.18`, which agree at the shorter precision.
- 4 holds. ci-pins-newest-interpreter asks for an "explicit carve out"; tool-pins holds the sentence that conflicts, and that sentence is the consultant's reading.
- 5 fails in part. The decisions do give no form, and `LAG_STATED` exists and rejects banchi's comment as the plan says. But its search result is wrong: degen records a full technical reason, and banchi names an owner's ruling.
- 6: the clone does show 3.12 at checks.yml:121 and :164. Why the brief's lines differ is unknown.
- 7 holds. The named readers exist. `ci_list` needs its `form` argument, because its default pattern refuses a dot, as in 3.12.
- Group choice holds. hooks/child_start.py:86 runs `lag` at session start, so a new group avoids that cost. Strict runs each entry of `GROUPS` except `scorecard`, so registration is enough.
- The counts of version lines for banchi, degen and q_max match the clones. I did not read the children's origin/main.

Simpler route: none keeps the whole outcome. Two parts can shrink. First, key on the `with:` input name instead of the action name; this also closes hole 4. Second, limit `engines_fault` to `>=` and a bare version, with `unknown` for other forms. Among the six clones only q_max has `engines`, and it uses `>=`. That gives up a verdict on `^`, `~`, `<` and `||` until a child uses one. The second is optional.

New helpers: I found no second home for them. `lag_steps` in lint/compliance_probes.py already returns each step with the own lines of its job, which hold `strategy:` and `env:`. The plan does not name it. It drops comments and line numbers, so it can serve matrix and env values but not the reason read.

Residual risk, not binding: a `pinned: <reason>` comment above a step may be about the action's SHA, and it would also excuse the version. Reading the reason only on the version line or directly above it would close that.

## Stage 3

### head
256a300bbf61b13344e31bec1f4f803df5de95cf

### report
Done
BUILT: class ChildToolVersions (lint/test_compliance_probes.py, just before class Strict, not after ChildLag, because it needs StrictSteps). Pushed to lane/child-tool-versions. Worktree: /home/user/claude-settings/.claude/worktrees/wf_068d95f7-885-3. Tag: new: none covers a child's stated tool versions against its CI and the parent's python pin.
Red run on 1b8658fd29 with a stub group that prints "in shape" (in the red-run copy only): 38 assert failures in 26 cases; the 6 pass-only controls are green. check_red_run passes. No real build has run these fixtures. No mutants yet: there is no code to mutate.
Contract for the builder
1. GROUPS["tool-versions"]. Verdicts: in shape (0), out (1), unknown (2), n/a (0). Item texts are as in the plan.
2. Read the parent pin from HERE/../.tool-versions at call time.
3. No home: one "<tool> home" item per tool, with one `add the line` value and all places. With several values it names `pinned: <reason>`. An old literal is folded in (the text holds 3.15), with no separate "newest" item. A reason never clears it.
4. Read <tool>-version and -version-file on any step's with: and on a job-level uses: call.
5. A version file outside the root is compared with the home. go.mod or pyproject.toml as a version file gives "<tool> in CI: unknown - ..." naming the file.
6. N.x is read at its precision. lts/*, latest, a range, or an alias in .nvmrc is unknown. An engines form that is not read is unknown.
7. The parse message shows no full path.
Deviations
- cheap-lints --diff: 41 of 53 pass, none fail, 12 unknown (listed).
Next
- Builder also owes: proof that setup-python and setup-node read .tool-versions with comments and two tools (change 7), the records (change 8), and the six-clone run on current origin/main trees (change 9). Mutants under hooks/mutants/ are owed after the build.

### unknown
[
 "cheap-lints checks-10: project-ops skill scaffold suite, Map check, Scanner trap suite (no verdict line)",
 "cheap-lints checks-11: Time-pinned new-finding, Tests set config, Stand-in signature, Hook stub, Cut list, Hook dup-name checks (no line)",
 "cheap-lints checks-3: all-jobs-passed job list check and its fixture suite, Rule mechanization audit (no line)",
 "Whether setup-python and setup-node accept the printed edit (change 7): not checked"
]

