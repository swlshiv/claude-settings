# One shared iPhone screen check: bin/screen-check

## The rulings

1. `bin/screen-check` is the one screen check of an iPhone app. A repo gives `.claude/screens-ios.json` (build command, app path, bundle id, screens) and no script of its own. The sizes and themes are those of skill `ios-apps`, held in the tool.
2. It boots and holds simulators only through `bin/sim-test`, folds only through `bin/duo-fold`, and builds under `bin/compile-queue`. It creates no simulator.
3. It fails on a missing or blank picture, on a picture taken with the app not running or byte-identical to the home screen's, on two screens whose pictures are byte-identical in one pose and theme, and on an outer screen that does not show the app after the second close. It never compares poses or themes. A session judges each picture.
4. A launch's picture that is blank or is the home screen's, while the app runs, is taken again, and so is an outer-screen picture the launch did not change: a busy Mac draws late. One picture gets `RETAKES` retakes at most. The retakes of one device share the time its hold leaves after the estimate. A retaken picture is named with its number of takes; the failures of ruling 3 judge the last one.
5. On each exit it puts back the fold, the theme and the status bar, and removes the app it installed. A step of that which fails fails the run and names the device's state. INT, TERM and HUP reach the running child, and the run waits for its clean-up.

## Why

home, mailaudit and degen each keep a copy of one screen-check script, and ios-adblock would add a fourth (decision `check-before-add`). home, mailaudit and degen move onto this tool in their own later lanes.

## Cost

Per run, and only when a session runs it (counts not pinned by a test): one build, one `sim-test --hold` per device (at most two), one `duo-fold` per posture, a terminate, launch, screenshot and `launchctl list` per picture, and one home-screen picture per pose and theme. A retake adds a sleep and a screenshot, and a retaken picture one more `launchctl list`. It writes the pictures and its plan file in a new folder under `TMPDIR`. It writes no log and starts no long-lived process.

Kind: process
Home: bin/screen-check
