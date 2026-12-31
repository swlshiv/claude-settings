---
name: ios-apps
description: Use in any repo that ships an iPhone app, before you draw or brief an iPhone mockup, before you change its build, tests, CI or shipping, when the owner asks for a new iOS app, before you fold or unfold an iPhone Duo simulator, or before an Xcode build, swift test, or a simulator lease or boot. Holds the one iOS standard every app follows, its mockup rules, and a starter that writes a new app at that standard.
---

Every iOS app of the owner works the same way: the same build, tests, phone install and TestFlight
path. This page is the standard. The look of each app stays its own: each app is its own product
(an owner ruling the iOS kit consultation records). Portability: every repo that ships an iOS app (home, degen, mailaudit,
ios-adblock). Not q_max, banchi or joyous, which ship none.

Read `ci.md` beside this file before you write or change a CI job for an app: the runner's Xcode, tests that must have run,
shards, simulators on a GitHub Mac, screenshots for a session with no Mac, and signing.

## The standard

| Area | Gold standard | Checked by |
| --- | --- | --- |
| Account IDs (team, phone, API key) | Once, in `~/.config/ios-ship/account.json` on the Mac. Never as `DEVELOPMENT_TEAM` in a project file, Makefile or workflow: `ios-ship` passes the team itself. A repo's `tools/ios-ship.json` may override a value (decision ios-ship-is-one-shared-tool, one shared ship tool), and the probe grades that `partial`. | `account ids` |
| Phone install and TestFlight | `make phone` first. `make testflight` when `make phone` fails. Both call `ios-ship` directly, with no script of the repo's own, and `ios-ship` queues its own compile (decision ios-mac-install-first, how a build reaches the phone). | `ship path` |
| Same commands everywhere | `make phone`, `make testflight` and `make native-check` in every repo, and each does the same job. Run the last as `compile-queue run -- make native-check`. | `make targets` |
| Where app logic lives | A Swift package in the repo (`<App>Kit`). Its tests run in seconds with no simulator. A tiny app may skip it, unless it saves to a server. | `kit package` |
| Project file | A short `project.yml`, made into the `.xcodeproj` by XcodeGen. Never commit the `.xcodeproj`. | `project file` |
| Swift language mode | 6.0 in the project, and `swift-tools-version` 6 or later in each package, with no language mode 5. | `swift 6` |
| Lowest iOS | iOS 26, unless a phone that must run the app is older. Write the reason in the repo either way. | by hand |
| Fast checks on every PR | CI pins the macOS image by the SDK the apps need. Today that is `macos-26` (or a larger runner of it), which holds the iOS 26.5 SDK. It runs the package tests and compiles every app on each pull request. It skips drafts and docs-only changes. A newer SDK may be on a preview image, labelled `xcode-<N>` (`ci.md`); the repo writes the SDK beside the label. An app that needs a newer SDK than any image holds adds `tools/ios-ci-exemption.json`, `{"sdk": "...", "reason": "..."}` (both non-empty strings, tracked in git), and compiles on the Mac through `make native-check`. The form waives the app compile only: the package tests and a pull-request workflow stay required on every PR, and `ci runner` stays a gap with no macOS workflow. The probe grades `ci checks` `pass` with `exempt: <sdk>` when it used the waiver. A broken, untracked or unreadable form is a gap. | `ci runner`, `ci checks` |
| Slow tests (UI, full suite) | Once per batch, through `make native-check`, on the Mac or a GitHub Mac (decision `iphone-runs-in-two-places`). Its UI tests run through the shared `sim-test`, and not on a pull request's CI. A repo that asks for the `native-check` status takes it from either place (`ci.md`). A GitHub Mac runs the full suite at a milestone (decision `swift-tests-at-milestones`). `sim-test` passes `-collect-test-diagnostics never`, so a failed test starts no diagnose. | `slow tests`, `test diagnostics` |
| Colours and spacing | One `tokens/tokens.json` per app. The Swift is generated from it, never typed by hand, and CI checks that it is current. | by hand |
| Test style | Swift Testing for new tests, XCTest for UI tests. Old tests are not rewritten in bulk: an old test is updated only when a change has to edit it. | by hand |

"Checked by" names the item of the `ios` probe: `python3 lint/compliance_probes.py ios <repo>` from
this repo (the `compliance-check` skill runs it). The hand row `ios-by-hand` of that skill reads a row checked by hand.

## The make targets

| Target | Does | Runs where |
| --- | --- | --- |
| `tokens` | writes the Kit's `Tokens.swift` from `tokens/tokens.json` | Mac |
| `tokens-check` | fails when `Tokens.swift` is stale | CI and Mac |
| `kit-test` | `swift test` on the Kit package | CI and Mac |
| `app-build` | XcodeGen, then a compile of every app for the iOS simulator | CI and Mac |
| `ui-test` | the UI tests on the shared simulator, through `sim-test` | Mac or GitHub Mac |
| `native-check` | all four checks above, once per batch | Mac or GitHub Mac (decision `iphone-runs-in-two-places`) |
| `phone` | `ios-ship install`: a Release build on the phone | Mac |
| `testflight` | `ios-ship testflight`: archive and upload; `--export-only [--method debugging\|release-testing]` exports an .ipa | Mac |

A pass on either counts: `native-check-post` posts the `native-check` status (`ci.md`, "What runs where").

To install from CI with no Mac beside the phone, a repo's workflow calls `actions/phone-install` of this repo, pinned
at `@stable`, on a Linux job. A Mac job first builds the .ipa (`testflight --export-only --method release-testing`). The
action is the one home of that install: a repo adds no tool of its own.

## Folding the iPhone Duo simulator

`simctl` cannot fold a simulator, and this Xcode has no Simulator app. Fold with
`bin/duo-fold <udid> <folded|half|open>`. It folds with `hinge` (artemnovichkov/hinge, owner choice
2026-10-25), reads the angle back, and refuses unless the angle is within 0.5 of 0 (folded) or 180 (open),
or within 10 of 90 (half). Exit 0 passes. Exit 1 is a refusal, with a `duo-fold:` line on stderr. Exit 64 means wrong
arguments. A hinge move that exits non-zero is noted on stderr, and the angle is still read. No
retry. The tool runs only on an arm64 Mac; on any other machine it exits 1 before any hinge call.
With `HINGE` unset, it fetches hinge v0.3.0 at its pinned commit,
`afb8f0bd277cb12187f0844a79542cbac35e7385`. The tool's pin is the one to use.
`~/.local/bin/hinge` (commit `abd539d6`) is for hand use. It opens no window. Never drive Device
Hub to fold.

- `hinge -d <udid> open|close|half|<degrees>|get|posture`. Run it outside the sandbox. When
  `-t 6` times out, read `posture`: the angle may be set already.
- Name the screen in each screenshot: `simctl io <udid> screenshot --display=LCD` for the outer
  screen, `--display=LCD-1` for the inner one. The default screen changes between runs.
- Close once, and check an outer screenshot shows the app before tests run. Only when it does not,
  open and close again and check once more; if it still does not, restart the simulator and close
  once. Measured
  (swlshiv/mailaudit PR 521): a first close after a boot made the outer display active 32 of 32
  times; a second one stuck in 5 of 24 jobs, and a restart freed it 2 of 2.
- UI tests anchor taps and drags on the app's window, not on `app`. With the phone open, `app`
  coordinates land on the dark outer screen.
- `hinge` uses private Apple APIs, so an Xcode update can break it. Then the owner folds by hand:
  Xcode > Open Developer Tool > Device Hub has Closed, Partial and Open buttons.

## Checking an app's screens

`bin/screen-check`, run in the repo on a Mac or a GitHub Mac (decision `iphone-runs-in-two-places`), takes a picture of each screen at every size and theme: the iPhone 18
Pro, and the iPhone Duo closed, half open and open, each light and dark. A run takes minutes: run it as
`~/.claude/bin/screen-check`, in the background. A repo names its build, app and screens in
`.claude/screens-ios.json`; the header of `bin/screen-check` gives the form. `--list` prints the pictures and starts
nothing. A run has no total time limit and takes a set of any size. A run holds its simulator for as long as it takes,
so a large set is kinder to other sessions one `--pose` at a time. The script fails on a missing or blank picture, on a picture with the app not running or byte-identical to
the home screen, on two screens whose pictures are byte-identical, and on a simulator it cannot put back. It judges
nothing else: open each picture and give a verdict per screen. No repo keeps a screen-check script of its own (decision
shared-screen-check,
one shared screen check).

## Sharing the Mac

Every session on this Mac shares its builds, its simulators and its disk. Each rule here holds in every repo on the Mac. Degen and home each copied these rules. This section is their one home.

- **The compile queue** (the one-build rule, now a queue, which widened degen `one-xcode-build-at-a-time` to every session on the Mac, at the coordinator's request on 2026-11-03). Another session's build does not block yours; the queue does. A build or test that compiles runs under `bin/compile-queue run -- CMD` and waits for a slot: a quarter of the CPUs, never fewer than 3 (`slot_count` in `hooks/compile_queue.py`). `bin/sim-test` and `bin/ios-ship` queue their own xcodebuild. An Xcode build, `swift test` and `make native-check` each count; run a bare one through the queue. The slots are cells in a git store on the machine: a local bare repo at `${CLAUDE_CONFIG_DIR:-~/.claude}/state/compile-queue.git`, never pushed (decision `lease`). A run also waits while the load brake reads the CPU as over its limit or the Mac's memory pressure as critical, and a full disk refuses it (decision `machine-load-brake`). A simulator crash means the Mac is overloaded: slow down and queue, and never retry at once (owner, 2026-10-27 19:33 CDT).
- **Leased simulators** (the lease rule, degen `shared-sim-lease`). On the Mac, no repo creates a simulator (a job on a GitHub Mac makes its own through `actions/sim-boot`: `ci.md`). A session that boots a phone simulator leases it through `bin/sim-lease`, the one home of the queue and the lease for all sessions on the Mac (owner, 2026-11-02 13:49 CST; decision `sim-lease-tool`). A reuse of a simulator already booted takes that phone's lease (waiting item 336, pick a, 12:31 CST Nov 7: a reuse takes the booted phone's lease). `bin/sim-test` does not take it yet; the Boot path bullet below states today's behavior. The Mac sim gatekeeper session reads `sim-lease status` and need not stay awake.
- **Phone simulators.** Claude may use three (home's iPhone simulators rule: owner, 2026-10-11; widened 2026-10-14, 2026-10-26 and 2026-10-29). Optimize every app for the Duo and the 18 Pro, Duo first (owner, 2026-10-26).
  - Slot 1, the Duo: named `iPhone Duo` (owner, 2026-10-11). Phones are named, never pinned by id (owner, 15:33 CST Nov 25 2026; home decision `sim-lease-tool`). `bin/sim-lease` finds it by that name. Fold it with `bin/duo-fold`, as above.
  - Slot 2, the second Duo: named `iPhone Duo 2`. `bin/sim-lease` finds it by that name.
  - iPhone 18 Pro: named `iPhone 18 Pro`. It replaced a deleted phone (owner, 2026-11-07 19:16 CST).
- **Boot bars** (degen `shared-sim-lease`). Phone simulators run one per slot, in any mix of Duo and 18 Pro, when the load bars allow (the load-brake-only ruling, `sims-load-brake-only`, owner 2026-11-12 21:59 CST). No count of booted devices stops a boot (decision `sim-lease-tool`, ruling 3). The next in line takes the first slot to become free. A phone simulator boots only while the CPU is under the load brake's limit (decision `machine-load-brake`; owner ruling 92a, 01:43 CST Dec 4 2026, retired the fixed caps of 100 and 60 and the 1-minute bar). Slot 2 boots only while slot 1 is in use (owner, 2026-11-02 14:28 CST). Boots go one at a time (Mac sim gatekeeper, 2026-11-02 14:34 CST). `bin/sim-test`, the one simulator test script, boots the 18 Pro only with `--device pro` and only after `sim-lease take --device pro` grants it. `bin/sim-lease` enforces the load bars and the slot rules on each grant.
- **Holder's duties.** A session that holds a phone simulator takes its lease with `bin/sim-lease take` and frees it with `bin/sim-lease give`. Those two calls are the start and end notices, and the queue orders the places (decision `sim-lease-tool`). `--pid` names a process that lives for the whole hold. A Bash tool call's own shell (`$$`) dies when the call ends, so its lease is reaped at the next call. A direct caller sets `--wait` under the tool's timeout and checks with `sim-lease status` that its lease is still listed. It shuts down each simulator it boots, after its check. It leaves each Duo as it found it, with no app running, except the PosterBoard store sim-test deletes. `bin/sim-test` itself deletes the PosterBoard store of the device it is about to boot; a holder deletes and erases nothing else. If a boot fails with "Data Migration Failed" while the CPU is under the load brake's limit, it shuts the device down and sends the Mac sim gatekeeper the load (owner, 2026-11-02 14:28 CST). A session whose turn is busy passes its place to the next session (owner, 2026-11-02 14:31 CST). It starts `take` only when it is ready to boot, and gives the lease as soon as it cannot use it (decision `sim-lease-tool`).
- **Boot path.** Boot a simulator through `bin/sim-test`. It runs on the Duo by default (`--device duo`; owner, 2026-11-02 13:17 and 15:03 CST) and on the 18 Pro with `--device pro`. It reuses the booted device of its role. A booted phone of the other kind does not stop it: a Duo may run beside the 18 Pro, and the reverse (owner, 2026-11-12 21:59 CST, ruling `sims-load-brake-only`). With none of its role booted, it boots the role's device. It takes one lock per device, so a second run on one device waits, and boots go one at a time under the boot lock. On its own boot, on reuse and on a hold it also sets the simulator's keyboard minimize pref off before the run, so no app sets it itself (decision `sim-test-is-the-one-boot-path`, ruling 11). On its own boot it also takes the role's lease from `bin/sim-lease` and boots the UDID `take --udid` prints. That tool waits for the queue and the load bars, and reads the load itself (`sysctl -n vm.loadavg`). Sim-test reads no load bar. The reuse path takes no lease. On its own boot it first deletes the device's PosterBoard snapshot store, which grows without bound (owner, 2026-11-13 00:51 CST; decision `sim-test-is-the-one-boot-path`, ruling 10). On its own boot it also tries to disable the Siri, intelligence, Mail and Spotlight daemons that crash on every boot; the list lives in `bin/sim-noise-services`. It runs the tests, then shuts down what it booted and gives the lease back. `--hold -- CMD` keeps that device under the same lock until CMD ends, with no total time limit; `--hold [--for S]` with no CMD keeps it for S seconds (default 300, max 900), for a design shot. Both then clean up the same way (decision `sim-test-is-the-one-boot-path`, rulings 8, 9 and 10). The guard rule `simulator-boot-bypass` refuses a raw boot. Two boot paths still skip the lock: an `xcodebuild -destination` that names a shut-down device, and the simulator MCP tool's `launch` (decision `sim-test-is-the-one-boot-path`, ruling 5).
- **Use sparingly.** Test in code first. Boot a simulator only for the one short Mac check per batch, or for a screen check of a large finished piece of work. A compile check that opens no simulator is always allowed: `xcodebuild build-for-testing -destination 'generic/platform=iOS Simulator'`. Phone installs on the real device stay allowed.
- **Disk floor** (home's disk-floor ruling, owner, 2026-10-20 21:45 CDT). Keep at least 15 GB free on the Mac (`df -h /System/Volumes/Data`). Check it before each build. Delete each lane's derived data and worktrees when its build or merge is done.
- **Checks.** `bin/sim-lease` enforces the boot bars and the slot rules for a boot through `bin/sim-test`; `lint/test_sim_lease.py` tests it. No check enforces the one-build rule, and none enforces the bars on the two boot paths that skip `sim-test`. The 15 GB floor has no check. Guard rule `simulator-boot-twin` refuses a boot that duplicates an idle device.

## Mockups

This section is the one home of the iOS drawing rules. The designer, skill `design-explore` and skill
`design-review` point here. An iOS repo, for these rules, is a repo whose device list
(`python3 ~/.claude/lint/layout.py devices <repo root>`) holds both Duo poses. Hook `blind_brief.py` uses
the same test, and refuses a designer brief there that does not name this skill.

Before you draw, fetch the current Apple pages below and read the parts you use. Do not draw from memory,
and type no number that a page you read does not give. If a page does not load, say in your notes that
the read is unknown, and use no number from it. In your notes, cite each page you used, with the date you
read it.

Each page below is a script shell with no text. Its text is at the same path under
`https://developer.apple.com/tutorials/data/`, with `.json` added, in the field `primaryContentSections`.
For example, `https://developer.apple.com/tutorials/data/design/human-interface-guidelines/buttons.json`.

Pages read 2026-10-28 (each answered 200):

| Page | What it gives a mockup |
| --- | --- |
| https://developer.apple.com/design/human-interface-guidelines/layout | Respect the system safe areas, margins and guides. The safe area is the part of the screen that the status bar, a toolbar, a tab bar or the Dynamic Island does not cover. Lay out by size class (compact or regular width), not by device type. |
| https://developer.apple.com/design/human-interface-guidelines/typography | SF Pro is the iOS system font. Use the built-in text styles: they give Dynamic Type. The page has the table of Dynamic Type sizes; the body style is 17 pt at the default size. |
| https://developer.apple.com/design/human-interface-guidelines/accessibility | On iOS, the default control size is 44x44 pt and the minimum is 28x28 pt. The default text size is 17 pt and the minimum is 11 pt. Let people make text larger, to at least 200 percent. |
| https://developer.apple.com/design/human-interface-guidelines/buttons | A button needs a hit region of at least 44x44 pt. |
| https://developer.apple.com/design/human-interface-guidelines/sheets | A sheet is for a simple task. In a sheet, Cancel goes on the leading edge of the top toolbar, and Done on the trailing edge. |
| https://developer.apple.com/design/human-interface-guidelines/lists-and-tables | Show text in a list or a table. |
| https://developer.apple.com/design/human-interface-guidelines/tab-bars | A tab bar is for navigation, not for actions. On iOS it floats above the content at the bottom of the screen. |
| https://developer.apple.com/design/human-interface-guidelines/toolbars | On iOS, a large title changes to a standard title when people scroll. The old navigation-bars page is gone (404); this page holds its guidance. |
| https://developer.apple.com/documentation/swiftui/navigationstack, https://developer.apple.com/documentation/swiftui/tabview, https://developer.apple.com/documentation/swiftui/list | The SwiftUI views that the mockup's navigation stack, tab bar and lists become. |

Draw with native controls and native proportions:

- Controls. Draw what SwiftUI gives: a navigation stack with a large title, lists, sheets, and a tab bar
  for the sections. Draw no control that iOS does not have, such as a hover state, a web page footer or
  a row of web buttons.
- Type. The app chrome's font-family starts with `-apple-system` or `system-ui`. Take each size from a
  Dynamic Type text style on the typography page, at the default size.
- Safe areas. Pad each frame with `env(safe-area-inset-top)` and the other insets, and keep content and
  controls out of the status bar and the home indicator areas.
- Targets. Make each tap target at least 44x44 pt.
- Dynamic Island slots. The compact leading and trailing slots are narrow. Each compact view gets 52.33 pt on
  the narrowest screens and 62.33 pt on the widest, per Apple's table. The minimal view is 36.67 to 45 pt wide,
  depending on its content size. The widths and the 28 pt circle are from Apple's Live Activities page, read
  2026-12-04. Size each view in these slots to its widest value, such as the longest countdown it can show.
  Where width is limited, such as iPhone in landscape, fit each compact and minimal view inside a 28 pt
  circle, using a short abbreviation, not a full text string. Prefer short forms, such as `1h 27m` or `h:mm`,
  over `h:mm:ss`. This covers those slots only, not the expanded view.

Draw the Duo first. Draw the folded pose, then the unfolded pose. Each pose is its own layout, by the
layout page's size-class rule: the unfolded pose uses its width, for example a list beside its detail. It
is never the folded layout made wider. Put each pose in its own frame, with
`data-device="iphone-duo-folded"` or `data-device="iphone-duo-unfolded"`. Draw the regular iPhone only
when the brief or the owner asks. No Apple page gives a Duo size: take each size from `layout.py devices`,
and when it says `not written`, draw at the brief's size and say so in your notes.

Before you report, run `python3 ~/.claude/lint/check_ios_mockup.py <mockup>` on each mockup. Exit 0 is
clean. It checks only that a part is there: the system font first, a safe-area inset, and both Duo frames,
folded first. It does not judge the look. The design reviewer gives each screen a verdict, `native` or
`web-like` (skill `design-review`).

## Saves and speed

A screen of an app never waits for the server: a press shows its result at once, and the save goes out behind it. The rules are
`~/.claude/docs/design/principles.md`, section "Saves and speed". They name the five kinds of act that may wait. Before you write or
change a press that saves, read them and `~/.claude/docs/design/saves.md`. That page names the Swift code to read first.

Test it in the Kit, with no simulator. Hold the answer in the test's own `URLProtocol` stub, and make the three checks of
`saves.md`: the next press does not wait and nothing says "saved" yet, a refused save comes back with its reason while the others
go on in press order, and, where the act offers it, Undo works while the save is out. An app with no Kit that saves to a server
gets a Kit for this: a UI test runs outside the app, so its stub cannot hold the app's answer. The hand row `save-tests` of skill `compliance-check` grades it.

## Test shapes

Pick the shape by what the test proves. Extends decision `test-practices` (P1: assert the outcome the person meets; P5: no fixed sleep, no clock). Where each kind runs follows the "Fast checks" and "Slow tests" rows above and decision `swift-tests-at-milestones`.

| What the test proves | Shape | Runs where |
| --- | --- | --- |
| A rule (a sum, a parse, a sort, a state change) | Swift Testing in the Kit, through `swift test`. No view, no simulator. | `make kit-test`, CI and Mac |
| A screen looks right | Render test: build the view, render it to an image at each size and theme the app ships in, and check the image. It never launches the app. | `make kit-test`, CI and Mac |
| A press, a gesture or a move between screens works | XCUITest smoke: one or two cases per screen. The `ui-test` target runs them through `sim-test` and has no fold step. Fold with `bin/duo-fold` before it. | `make ui-test`, Mac or GitHub Mac, once per batch |

- Never test a rule through the UI, and never launch the app to see a layout. Each costs a simulator for what a faster shape proves.
- A render test names every size the app ships in. A size left out is untested.
- Every UI tap goes through one helper in the UI test target. The helper taps at the centre of the drawn shape's frame, never at a guessed offset. On the Duo, the helper anchors on the window, as in "Folding the iPhone Duo simulator".
- A UI test waits on state: `waitForExistence`, `waitForNonExistence`, or a predicate on an element's value. It never sleeps and never reads a clock (P5).
- Each wait takes the one bound, `UIWait.hang`, and no number of its own: `waitForExistence(timeout: UIWait.hang)`. The bound ends a hang only, and a wait returns as soon as what it waits for is there. It is nine tenths of the hang stop, so the test names what is missing before the stop ends the run. The assert around a wait has a message that names it: without one the error line says only that the assert failed. A wait that no XCTest call makes uses `UIWait.until { ... }`. An absence check first waits for an event, then looks once.
- Its home is `templates/native/__APP__UITests/UIWait.swift.tmpl` of this skill. Each app commits an equal copy as `UIWait.swift` in its UI test folder. The `ios` probe of skill `compliance-check` warns when a copy differs in more than its line ends.
- Each UI test class sets `continueAfterFailure = false`, so one failed wait does not pay the bound twice.
- A bug a press or gesture lets through gets a smoke case on its screen. A bug a rule lets through gets a Kit test.
- A compact or minimal Dynamic Island view gets a render test at its widest value, the longest text it can
  show. Frame each compact view at 52.33 pt wide, and the minimal view at 36.67 pt, its narrowest width. The
  render shows that whole value inside that view's frame, with no truncated text.

## A new app

Run the starter from this skill's folder. It writes into an empty folder, or into a repo that has
none of its paths. It never overwrites a file and never runs git.

```
python3 scripts/new_app.py <dest> --name Tally --bundle-id dev.example.tally --repo-url https://github.com/<owner>/<repo>.git
```

It writes `project.yml`, the Makefile above and the `TallyKit` package with one Swift Testing test.
It also writes one UI test, `tokens/tokens.json` with its generator and the generated `Tokens.swift`,
the CI workflows (`ios.yml` and `iphone.yml`) and the `tools/ios-ship.json` entry. Then:

1. Run `compile-queue run -- make native-check` on the Mac, or start the `iphone` workflow (by hand, or with the label
   `iphone-ci`) to run it on a GitHub Mac (decision `iphone-runs-in-two-places`). A pass there posts the `native-check`
   status on the head. On the Mac, commit and push first: else the checks can pass with no status posted.
2. Add a 1024 px icon to `native/Tally/Assets.xcassets/AppIcon.appiconset`. App Store Connect
   refuses an app with no icon.
3. Register the bundle ID on the Apple team, then run `make phone`.

`tests/test_new_app.py` proves the tree the starter writes. No test here compiles it: the first
`compile-queue run -- make native-check` does.

## What this page does not cover

- When to install on the phone after a merge. It waits on the owner.
- A shared Swift package across the apps. None exists.
