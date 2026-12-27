# Code gaps found by the ci-hygiene review (Dec 24, 2026)

Repo: swlshiv/claude-settings. Branch for all work: `lane/ci-code-gaps`, cut from `origin/main`. Read code from `origin/main`.

Prior work: `bin/item-search --prior-work` for "playwright-setup macOS browser cache path", "compliance probe xcode runner label macos" and "ios starter workflow timeout-minutes hang shell": 0 hits each, pull requests: unknown to the search. By REST, no open pull request title names any of them.

Found by: a two-way review of skill `ci-hygiene` against our code, each finding challenged by a second agent. Governing decisions: `hang-stop` (no time caps, the hang shell), `ci-checkout-cut` (depth 0 names its reader), `playwright-install-once`, `one-browser-setup-no-apt`.

## The gaps

1. `actions/playwright-setup/action.yml`, step "Cache the browsers": it caches `~/.cache/ms-playwright` on every OS. Playwright keeps browsers in `~/Library/Caches/ms-playwright` on macOS and in `%USERPROFILE%\AppData\Local\ms-playwright` on Windows, so a cache there holds nothing. Pick the path by `runner.os`. Linux keeps today's path and key. Do not set PLAYWRIGHT_BROWSERS_PATH. Tests: `actions/playwright-setup/test_action.py`. Also correct decision `one-browser-setup-no-apt` where it states the one path.
2. `lint/compliance_probes.py`: GitHub's preview Mac images are labelled `xcode-N` (the child repos home, mailaudit and degen use `xcode-27`). The probe reads only labels that hold `macos`: `MACOS_IMAGE` (near line 967), the draft-job readers (near 2397-2401 and 2697-2720) and the module docstring (near 161). So a repo on `xcode-27` reads as a `ci runner` gap, and a draft Mac job there reads as Linux. Give "is this a macOS label" one home and use it in each place: a label that starts with `macos-` or matches `xcode-<number>`, on its own or in a flow list. `IOS_RUNNER` stays the standard's pinned image: decide from the code whether `ci runner` should pass an `xcode-N` label, and say what you chose and why. A label such as `my-xcode-tools` is not macOS. Tests: `lint/test_compliance_probes.py`.
3. `skills/ios-apps/templates/.github/workflows/ios.yml.tmpl`: it sets `timeout-minutes` three times and has no hang shell, which decision `hang-stop` forbids. Remove each `timeout-minutes`. Add the hang-shell `defaults.run.shell` line, and the "Download hang-shell" step in each job with a `run:` step and no claude-settings `uses:` before it, both exactly as `skills/ci-hygiene/snippets.md`, "Hang stop in a child repo", gives them. Its diff base is `github.event.pull_request.base.sha`, which goes stale when the base moves: on a pull request, diff against `HEAD^1` of the merge commit instead, and run everything when that cannot be read. Its triggers stay. The starter's tests are under `skills/ios-apps/tests` (and any lint test that reads the template). The rendered workflow must pass the compliance `ci` probe's `hang-stop` item.
4. `.github/workflows/impeccable-sync.yml` and `.github/workflows/branch-sweep.yml` grant `contents: write` at the top level of a public repo. Put `contents: read` at the top, and the write (plus `pull-requests: read` for the sweep) on the one job that needs it. In `branch-sweep.yml`, add above the `fetch-depth: 0` checkout a comment that names its history reader (`actions/branch-sweep` reads branch ancestry; decision `ci-checkout-cut`). Check first that no test pins today's block.
5. `merge/merge_args.py`, near line 81: the help of `--touched-tests` says a test whose path names `mutate` "runs with no hang stop". The code gives every test the hang stop, and `merge/test_merge_lane_touched.py` pins that. Delete the false clause.

## Not in this lane

`skills/ci-hygiene/*` and `skills/ios-apps/SKILL.md`: another branch rewrites them now. `push-skip` and matrix names. Any change that weakens a test.

## Failure classes

A test that fails is a claim: re-point it only when a ruling covers it, else report it. Test each reader on a comment, a quoted value and a flow list. A read that cannot run is unknown, never a pass.

## Commits

Each commit ends with these two lines:
Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

Commit subjects are plain English. Add a `Verified:` line that names the check that was run and its verdict. Run each check through `~/.claude/bin/verdict`. Push with `git push origin HEAD:lane/ci-code-gaps`. Open no pull request.

## Report

Under 25 lines: per gap, what changed (file and line), the check that proves it, and what you left unknown.
