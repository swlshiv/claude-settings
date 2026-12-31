# iPhone apps in CI

What an Xcode job on a GitHub Mac needs. Skill `ci-hygiene` holds the rest: when each run starts, how a scope flag keeps
a Mac from starting (`platforms.md`, Mac runners), and the hang stop. The owner's own Mac follows "Sharing the Mac" in
`SKILL.md`.

## What runs where

| Check | Where |
| --- | --- |
| Package tests, and a compile of every app | CI, for each pull request that changes the app: on the ready run, or in the merge queue run where the base has a queue |
| UI tests | the owner's Mac or a GitHub Mac, once per batch, through `make native-check` (decision `iphone-runs-in-two-places`) |
| The full suite, UI tests included | a GitHub Mac, at a milestone (decision `swift-tests-at-milestones`) |
| Screenshots | the owner's Mac, or a GitHub Mac through a workflow started by hand (below) |

Where CI is off in a private repo, `make native-check` on the Mac is the gate for all of it (decision `private-repos-no-ci`).

When a slow suite runs off CI, the script that ran it posts a commit status on the tested head, one per part. A cheap
Linux job then gates the pull request on that status. Never post the status by hand. A line in the pull request's text is
no proof.

The `native-check` status has one poster, `native-check-post` (its header holds the refusals). The repo's script calls it
after the checks pass, on the owner's Mac or in a GitHub Mac job. The job's checkout takes the head commit, not a
pull request's merge commit, and the job holds `statuses: write`. The starter's `iphone.yml` is the form. On the Mac,
the starter's `make native-check` posts after its checks pass. When the post is refused (an uncommitted file, no GitHub
repo, a commit not pushed), the run still passes, prints why and posts no status.

## The runner and its Xcode

- Pick the label by the SDK the code needs, never `macos-latest`. A newer SDK may be on a preview image labelled
  `xcode-<N>`. Look for one before you waive the compile. Write down which image ends the need for it.
  Say why beside the label: one comment block in a workflow, or one paragraph of a decision record, holds the label and
  the word `SDK`, or `ci runner` stays a gap.
- Print the Xcode version in the first step, and fail when it is too old. An older Xcode can leave newer code out of the
  build without a word, where the code asks for the SDK by a compile condition.
- The Mac images our repos use had no XcodeGen: `command -v xcodegen >/dev/null || brew install xcodegen`.

## Tests

- **A green `xcodebuild` does not say that a test ran.** It exits 0 when `-only-testing` matches nothing. Read the
  `.xcresult`. Fail on zero tests, and when a class you asked for is missing. Give no test a retry (decision
  `test-practices`, P6). List the skipped tests in the job summary.
- Set `CODE_SIGNING_ALLOWED=NO`. A Keychain test then fails, or must skip, so record that only a signed run covers it.
- Pass `-collect-test-diagnostics never`.
- Compile the other schemes with `-destination 'generic/platform=iOS Simulator'`. That needs no simulator.

## Shards

`xcodebuild` has no shard flag.

1. Read the test classes from the sources. Give each shard its own list by `-only-testing`.
2. Balance the lists by measured seconds.
3. Fail a shard whose list is empty. With no `-only-testing`, `xcodebuild` runs everything.
4. Build once in each job with `build-for-testing`, then run `test-without-building`.
5. Add up the build and the simulator's start before you add a shard: each shard pays both. In degen a serial run was
   cancelled at 90 minutes (run 41792080302), and its app build and suite alone took 28.5.

## The simulator on a GitHub Mac

- A GitHub Mac has no booted simulator, no lease tool and no `~/.claude`. "No repo creates a simulator" and the lease
  rules are for the owner's Mac only.
- Boot the phone with `actions/sim-boot`, never with a script of the repo's own:
  `uses: swlshiv/claude-settings/actions/sim-boot@stable` with `devices: duo`, `pro` or `duo pro`.
- A job that asks for the Duo says `runs-on: xcode-27`. `macos-26` holds no iPhone Duo device type.
- Later steps of the job run the same commands as on the Mac: `sim-test` (through `make ui-test`), `screen-check` and
  `duo-fold`. The booted UDIDs are in `SIM_UDID_DUO` and `SIM_UDID_PRO`.

## Screenshots on a GitHub Mac

A workflow that a session starts by hand (decision `iphone-runs-in-two-places`). It is not a required check, and
`all-jobs-passed` does not need it. Its job says `runs-on: xcode-27`, for the Duo. Its steps: the checkout, XcodeGen,
`actions/sim-boot` with `devices: duo pro`, then `mkdir -p "$RUNNER_TEMP/shots"` and
`TMPDIR="$RUNNER_TEMP/shots" DUO_FOLD_WORK="$RUNNER_TEMP/duo-fold" screen-check` (the repo's `.claude/screens-ios.json`,
`SKILL.md`, "Checking an app's screens"), then an upload step with `path: ${{ runner.temp }}/shots/screen-check-*`
(a `path:` expands no shell variable) and `if-no-files-found: error`. The folder must exist, or the pictures land elsewhere. `DUO_FOLD_WORK` keeps the hinge clone out of it.
A label may start it too. A label's run marks the pull request's head,
so a red one blocks the merge: prefer the start by hand.

- Use fixture data, and no secret. Where a secret cannot be avoided, scan the images' folder before the upload.
- Upload the image folder only, and keep it a few days.
- Do not start it on the branch of a pull request whose head already has a run: a red run there blocks the merge. Use a new
  branch (skill `ci-hygiene`, `snippets.md`, section 5b).

## Signing and TestFlight from CI

- A fresh runner has an empty keychain, so automatic signing with `-allowProvisioningUpdates` makes a new Apple certificate
  on each run. Apple caps how many a team may hold. At the cap, releases stop.
- Import one stored `.p12` into a throwaway keychain. Fail when the secret is empty. Count the signing identities before
  and after the build, and fail when there is a new one. Delete the keychain in a step with `if: always()`.
- Home's `testflight.yml`, "Import the signing identity", is the model, with one change. On an empty secret, Home's file goes on and lets
  Xcode make a certificate. Your copy must fail there. Skill `ci-hygiene`, `platforms.md`, "Releases and
  secrets", holds the rest.
- To put a build on the phone from CI, use `actions/phone-install` (`SKILL.md`, "The make targets").
