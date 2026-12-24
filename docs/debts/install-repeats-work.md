# install.sh repeats work when nothing changed

- **What.** `install.sh` runs `npm ci` and `npx playwright install` on every install, with no check that `package-lock.json` changed. `merge/install_from_main.sh` runs all of `install.sh` after every merge, even when the pin did not move. Owner, 16:05 CST Dec 24, 2026: "yet another gap" and "fix please". A cloud install skips both commands. `install.sh` also starts one `readlink` process per landed file to find that a link is already right.
- **Where.** `install.sh`, the step that logs `npm ci ran in`, and `land_dir`.
- **Decision.** none.
- **Retire.** `install.sh` skips both commands when `node_modules` matches the lock file and the browser build is present, and runs them otherwise. It checks a right link with no process start. Shown by `hooks/test_install_src.sh`.
