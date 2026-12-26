# One shared iPhone screen check: bin/screen-check

## The rulings

1. `bin/screen-check` is the one screen check of an iPhone app. A repo gives `.claude/screens-ios.json` (build command, app path, bundle id, screens) and no script of its own. The sizes and themes are those of skill `ios-apps`, held in the tool.
2. It boots and holds simulators only through `bin/sim-test`, folds only through `bin/duo-fold`, and builds under `bin/compile-queue`. It creates no simulator.
3. It fails on a missing or blank picture, on a picture taken with the app not running or byte-identical to the home screen's, on two screens whose pictures are byte-identical in one pose and theme, and on an outer screen that does not show the app after the second close. It never compares poses or themes. A session judges each picture.
4. No fixed wait (owner, 14:51 CST Dec 26, 2026; decisions `test-strategy-reset` and `test-practices`): a picture counts once `STILL` takes in a row are byte-identical and it is wanted, with a one-second pause between two takes. One failed screenshot is tried once more. A blank or home-screen picture of a launch is unwanted, and so is an outer-screen picture the launch did not change. One picture gets `RETAKES` takes beyond `STILL` at most, and only while the time left in the hold covers one more take and the pictures still to come, at the cost measured so far in the run. After all its takes, ruling 3 judges the last one, and a wanted picture that never held still is kept, passes and is named. A picture whose takes the hold cut short fails. A picture taken more than `STILL` times is named with its number of takes. A home-screen picture that is blank or never held still is no baseline, and the run fails. When the hold has no time for one more picture, the device's run stops, names how many of its pictures it took, and fails. The limit: a drawn screen that changes after it held still for `STILL` takes (a still "Loading" text, late data, a scroll at launch) is taken as it stood; the session that opens the pictures judges that.
5. On each exit it puts back the fold, the theme and the status bar, and removes the app it installed. A step of that which fails fails the run and names the device's state. INT, TERM and HUP reach the running child, and the run waits for its clean-up.

## Why

home, mailaudit and degen each keep a copy of one screen-check script, and ios-adblock would add a fourth (decision `check-before-add`). home, mailaudit and degen move onto this tool in their own later lanes.

## Cost

Per run, and only when a session runs it (counts not pinned by a test): one build, one `sim-test --hold` per device (at most two), one `duo-fold` per posture, a terminate, launch, `launchctl list` and `STILL` screenshots with a sleep between two per picture, and one home-screen picture of `STILL` screenshots per pose and theme. A retake adds a sleep and a screenshot, and a retaken picture of an app one more `launchctl list`. It writes the pictures and its plan file in a new folder under `TMPDIR`. It writes no log and starts no long-lived process.

Kind: process
Home: bin/screen-check
