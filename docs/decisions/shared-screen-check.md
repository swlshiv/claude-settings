# One shared iPhone screen check: bin/screen-check

## The rulings

1. `bin/screen-check` is the one screen check of an iPhone app. A repo gives `.claude/screens-ios.json` (build command, app path, bundle id, screens) and no script of its own. The sizes and themes are those of skill `ios-apps`, held in the tool.
2. It boots and holds simulators only through `bin/sim-test`, folds only through `bin/duo-fold`, and builds under `bin/compile-queue`. It creates no simulator.
3. It fails on a missing picture, on two screens that give one picture in one pose and theme, and on an outer screen that does not show the app after the second close. It never compares poses or themes. A session judges each picture.
4. On each exit it puts back the fold, the theme and the status bar, and removes the app it installed.

## Why

home, mailaudit and degen each keep a copy of one screen-check script, and ios-adblock would add a fourth (decision `check-before-add`). home, mailaudit and degen move onto this tool in their own later lanes.

## Cost

Per run, and only when a session runs it (counts not pinned by a test): one build, one `sim-test --hold` per device (at most two), one `duo-fold` per posture, and a terminate, launch and screenshot per picture. It writes the pictures and its plan file in a new folder under `TMPDIR`. It writes no log and starts no long-lived process.

Kind: process
Home: bin/screen-check
