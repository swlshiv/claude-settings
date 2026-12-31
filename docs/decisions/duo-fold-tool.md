# bin/duo-fold is the one fold for the iPhone Duo simulator

## The rulings

1. Owner ruling, Degen item 187, 2026-11-09 20:16 CST: the Home repo's `scripts/duo-fold.sh` at commit `e7f2b5d6` becomes a claude-settings tool, `bin/duo-fold`, next to `bin/sim-test` and `bin/sim-lease`. Every repo that uses the iPhone Duo calls it. Until this merges, Degen and Home keep their copies (owner, 2026-11-09 20:22 CST).
2. `bin/duo-fold <udid> <folded|half|open>` folds the Duo with `hinge`, reads the angle back, and refuses unless it is within 0.5 of 0 (folded) or 180 (open), or within 10 of 90 (half: a real Duo settles between 85 and 95, measured 2026-12-24). Exit 0: the angle passes. Exit 1: a refusal, with a `duo-fold:` line on stderr saying why. Exit 64: wrong arguments, and hinge is not called. A hinge move that exits non-zero is noted on stderr, and the angle is still read. No retry. The tool runs only on an arm64 Mac; any other machine exits 1 before hinge is fetched or run. With `HINGE` unset, it fetches hinge v0.3.0 at the pinned commit `afb8f0bd277cb12187f0844a79542cbac35e7385`. It uses a clone under `DUO_FOLD_WORK` only when that clone holds every file of the pin. Otherwise it clones into a new folder there, and changes no other folder.
3. One home. `bin/duo-fold` is the only copy of the Duo fold. Degen and Home call it and keep no copy once they switch.
4. Cost, per call: one `uname -m`, one `awk` for the tolerance check, one hinge move and one `hinge get`. With `HINGE` unset, also one `git diff` against the pin on each call (one for each older clone it passes over too). With no whole clone, also a `mktemp`, a `git` clone, a checkout of the pin and one more `git diff`. A clone that lost files stays on disk. A log file is written only when `DUO_FOLD_LOG` is set; unset, hinge's output goes to stderr. Hinge's own helper compiles once on first use into `~/.cache/hinge`, and again when its source or Xcode changes (read from hinge at the pinned sha; not run here) (unmeasured). No daemon, no timer.

Test: `lint/test_duo_fold.sh`, with stubbed `uname`, `hinge` and `git`; its work folder cases run real `git` against a local fixture repo. It checks the exit codes, the 0.5 tolerance of folded and open, the 10 degrees of half, no retry after a failed move, the arm64 refusal before any fetch or hinge call, and wrong arguments. It checks that a damaged or half-made work folder is built again, that a whole one is used with no clone, and that a fold during another's clone passes.

Not proven here: there is no Mac or simulator in the cloud. The real text that `hinge get` prints, and whether the Duo folds, are untested here. The stubs write the angle in the form the tool expects. The real pin is not fetched here.

Dated by: a new hinge pin in `bin/duo-fold`, or a change to its exit codes. The iOS skill section (`skills/ios-apps/SKILL.md`, "Folding the iPhone Duo simulator") repeats both.

Kind: process
Home: bin/duo-fold
