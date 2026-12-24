# CI pins of claude-settings actions

## The ruling

Owner, 2026-10-26 (gripe on the degen Duo batch): "doesn't this just mean CI is old? why would we conform". A child repo's CI and a local session run the same claude-settings tools. When they differ, the pin moves; the prose does not conform to the old pin.

How the pin moves: owner, 2026-11-11 14:05 CST, typed: "on r44 yea agreed A build all 3". R44 part 1 (`docs/plans/restart-plan.md`): child CI runs claude-settings actions from the stable branch, not a commit pin, so each tested change reaches every child at once. A repo other than claude-settings pins every `swlshiv/claude-settings/actions/<name>` at the literal `@stable`. A SHA pin of one needs a known exemption with the owner's grant (decision `compliance-defined`).

Outcome protected: a lane never loses a CI run, or its place in the batch, to a lint that claude-settings main already replaced.

## The design

- Skill `ci-hygiene` holds the pin form (step 7, audit item 8).
- Skill `ci-hygiene`, step 8 (Batch lanes): a CI lint red that `bin/ste-changed` passes, while it blames an old ste-lint pin, is not a strike. The session moves that pin to `@stable` in a lane of its own, with no question.
- `all-jobs-passed` takes `@stable` only. Decision `all-jobs-passed-pins-stable` holds its ruling.
- Third-party action pins keep full-SHA pinning.
- A commented-out pin is not a pin.
- `bin/ste-changed` lints and reads pins from one checkout: the one beside its real path when that holds `actions/ste-lint`, else the one the global CLAUDE.md points at (hooks/guard_pointer.py `pointer_checkout`). A copy install has no `actions/` and is no git repo.
- `bin/ste-changed` reads each `claude-settings/actions/ste-lint@<sha>` and `claude-settings/actions/zizmor@<sha>` pin in the linted repo's `.github/workflows`. For each action it compares the files CI runs for it at the pin with this copy's (the table `PINNED`: `lint_files()` for ste-lint, `actions/zizmor/action.yml` and `run.sh` for zizmor). `lint_files()` is the hand list `LINT_HAND` plus each `lint/` and `hooks/` file the linter imports at any depth from `LINT_ENTRIES`; `hooks/pin_files.py` is the one home of that walk. `bin/ci-job` and `merge/merge_lane_lint.py` walk no import: each one's key hashes the tool folders whole plus `LINT_HAND`. One pin gets one verdict line, named for its action. On a difference it prints the pin, its date, its line and the remedy, and a direct run exits 3 even when the lint passed. Under `bin/ci-job --lint` (the lane lint) drift is a note on the step's PASS line, not an exit (`STE_CHANGED_PIN_NOTE=1`, set on that step alone; a `--step` run, as merge's ready checks use, still exits 3; the variable and the line's marker live in `hooks/pin_note.py`). The note holds the whole drift line, remedy included, and `merge --lane-lint` prints it on its PASS. A failing lint stays FAIL. An equal pin prints one line and changes nothing. A pin this clone does not hold is unknown and changes no exit code.
- Local twin: `bin/ci-job --lint` runs zizmor's `run.sh` in place, from the local tree. CI runs the pin. `bin/ci-job --pinned` runs the pinned tree only for a SHA pin of `zizmor` or `code-check`. A `ste-lint` step, and a `@stable` pin of any of the three, runs the local copy. The "with no question" grant covers ste-lint pins only. `code-check` also runs in place under `bin/ci-job`, but `bin/ste-changed` does not read its pin yet (debt `code-check-pin-drift`).
- Known gap: `bin/ste-changed` does not read a `@stable` pin. `hooks/action_pin.py` `pin_regex` matches `<owner>/claude-settings/actions/<action>@<40-hex sha>` only (read at origin/main 25016106e12, 2026-12-24). So a `@stable` line gets no verdict, not even unknown, and changes no exit code. Nothing tells a session that its copy differs from stable. The printed remedy still says to move the pin to claude-settings main. Reading `@stable` is part of roadmap step `child-ci-actions-follow-stable`. No code changed here.
- The drift check reads each SHA pin of `ste-lint` and `zizmor`, one not yet moved to `@stable` too.
- Pins stay current on demand: the session that runs the tool sees the drift and moves the pin. No bot and no schedule. Rule `outcomes-mechanize-rules` allows on-demand reads, and a timer only when its record shows it costs less than it saves.

## Why not a bot

- Dependabot: it does not bump these pins. Read from dependabot-core's source at f0feb6f (2026-10-26), not run live: `UpdateChecker#latest_commit_sha` in `github_actions/lib/dependabot/github_actions/update_checker.rb` returns nothing when the action's repo has no version tag. claude-settings has no tags (`git ls-remote --tags`, 2026-10-26).
- A scheduled bump PR, like ios-adblock's `pin-bump.yml`: it opens a PR in each child repo on a timer, whether or not a session works there. Each bump moves a check's verdict with nobody reading it.
- Renovate's `git-refs` manager, as `renovate.json` uses for one pin here, could track main. It needs the Renovate app in each child repo, which is unknown. Revisit it if a kept SHA pin drifts and costs CI runs.

## Safety holes, named

- (a) Only SHA pins of `ste-lint` and `zizmor` are checked. `code-check` runs in place under `bin/ci-job` too, and its SHA pin can drift unseen (debt `code-check-pin-drift`). SHA pins of `stamp`, `readme-links`, `ci-alarm` and `ruling-kind` can drift unseen as well; they have no local twin. A `@stable` pin has no commit to drift from, and no drift check reads it (known gap above). `all-jobs-passed` takes `@stable` (decision `all-jobs-passed-pins-stable`).
- (b) A session that never runs `bin/ste-changed` before a push still meets an old SHA pin in CI. The no-strike rule above covers that red.
- (c) Moving each child repo's SHA pins to `@stable` is open work: roadmap step `child-ci-actions-follow-stable`.
- (d) Any byte change in an action's `PINNED` files (`lint_files` for ste-lint) is drift, a comment edit too. The line says a line can pass here and fail CI, not that one will.
- (e) The check reads the commit at the clone's HEAD. It misses lint edits that are not yet committed.

Kind: process
Home: bin/ste-changed

Interpreter pins: decision `ci-pins-newest-interpreter`.
