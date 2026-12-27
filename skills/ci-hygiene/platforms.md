# Platforms: Mac runners, browsers, packages, containers, releases

Read the section your job needs. Each lesson here cost one of the owner's repos a red run, a long wait or a broken
release. Prices, limits and labels were read on 2026-12-24. Read them again before you size a job by one.

## Runners

- A `-latest` label changes its system with no commit of yours. When a job breaks with no change, read the image
  version first. Name the version in the label where the toolchain or a screenshot matters, and put it in cache keys.
- Standard Linux runners have 4 CPUs in a public repo and 2 in a private one. Do not carry a job time from one to the
  other.
- `-large` and `-xlarge` runners bill in public repos too.
- An image does not hold every tool. `ubuntu-24.04` had no zsh. The Mac images our repos use had no XcodeGen. Guard each
  install with `command -v`.
- **Code that differs per system.** Give each act one function, with one part per system beside it (decision
  `tool-names-one-table`). Take the system as an argument, so that a Linux test runs each branch. A fake proves the
  caller, never the part. Record a part that no runner runs as not proven by CI.

## Mac runners

For any Apple build or test, also read `../ios-apps/ci.md`.

- **Use a Mac only for what needs one:** `xcodebuild`, Apple SDK tests, a font that only macOS has, and checks on what a
  Mac built. Shell, Node and lint suites go to Linux. In a private repo a macOS minute costs about ten Linux minutes
  ($0.062 against $0.006).
- **Count the slots.** All repos of one account share the macOS slots: 5 on Free, Pro and Team, 50 on Enterprise, larger
  Macs included. Read the account's plan. Never copy the number from another repo. `max-parallel` caps one matrix in one
  run only. Two runs at once can still take every slot, so leave some free for the runs that gate a merge.
- **A second platform may run less often.** Where the same suite also runs on Linux, its Mac or Windows run may be
  weekly and by hand, outside the required check, with an issue on red.

**Never let a step-level skip start a Mac.** The runner still starts, and still bills. Three forms work:

1. The label follows the scope flag. A change that does not touch the app then passes on Linux with every step skipped.
   Pick Linux only when scope passed and the flag is exactly `'false'`. A form that tests `== 'true'` picks Linux when
   the scope job fails, and the tests are skipped green.

   ```yaml
   app:
     needs: scope
     if: ${{ !cancelled() && needs.scope.outputs.pr_full != 'false' }}
     runs-on: ${{ needs.scope.result == 'success' && needs.scope.outputs.app == 'false' && 'ubuntu-latest' || 'macos-26' }}
     env:
       WORK: ${{ needs.scope.result != 'success' || needs.scope.outputs.app != 'false' }}
     steps:
       - name: App tests
         if: env.WORK == 'true'
         run: make app-build
   ```

   The `pr_full` clause keeps the job off a draft, and off a ready PR whose base has a queue (`snippets.md`, "Child form on
   a merge queue"). Where your `scope` job does not run `actions/queue-scope`, that output is empty and the clause is true, so
   add `!github.event.pull_request.draft &&` too. The rollup names the job in `scope-skips`: `'{"app":["pr_full"]}'`. The app's own flag needs no entry
   there. Under a `push-skip` job, add `needs.scope.result != 'skipped' &&` before the `pr_full` clause. Any check that
   reads this job as proof must read the app flag too, because a job whose steps all skipped reads green.
2. A job-level `if:` on the flag, with the job named in `scope-skips` (`snippets.md`, section 19).
3. For a matrix, a cheap job prints the list of legs, and the matrix reads it with `fromJSON`. A leg that is not on the
   list never starts. An empty matrix is an error, so keep one cheap leg.

**A self-hosted Mac** keeps files and logins between jobs, and may have no Homebrew and no keychain. Check out with
`clean: true`, and clear your scratch folders first. Avoid one on a public repo: a fork can name its label in the fork's own
copy of the workflow. Where the owner's record allows it, the guard is the repo setting that makes every outside
contributor's run wait for approval (`all_external_contributors`; decision `mac-runner-try`).

## Browsers

- **Install** with `swlshiv/claude-settings/actions/playwright-setup@stable`. It takes the version from the lockfile, and
  runs no apt for Chromium, because the Linux image has the libraries (decision `one-browser-setup-no-apt`). Never write
  the browser's folder path by hand: ask Playwright for it.
- **Pin what the page reads.** Set the time zone and the locale in the browser config. Check which font the runner picks:
  every width and layout check depends on it. A screen that needs a font only macOS has needs a Mac runner, started only
  by a change that can move a screen.
- **Keep the evidence before the first run.** Record a trace on failure. When the job is red, upload the results folder,
  with the shard number in its name, and keep it a few days. A trace holds network traffic, so see "Releases and secrets"
  where the job holds a secret.
- **Before you shard** a slow browser suite, try these. They cost no extra job:
  1. Serve a fresh production build that the run made, not the dev server. In q_max the suite took 11,584 s on the dev
     server and 5,552 s on a build (674 and 685 checks).
  2. Replace fixed sleeps with one wait for a still page, or with a fake clock.
  3. Set the workers to the measured CPUs. A starved browser fails on whatever it was waiting for, so fix the load before
     you change an assert.
- **Screen checks.** On a pull request, run them only when a change can move a screen. A sweep of every screen that takes
  hours runs by hand or daily, with the changed screens checked before the PR goes ready. Run them headless. Upload the
  images from the job, so a session with no screen can read them. Shots from two systems, or from two image versions, do not
  compare.
- A browser run that only works on the owner's Mac is recorded as not proven by CI.

## Packages and caches

- **Who can read a cache.** A run reads the caches of its own branch and of the default branch. A pull request's run also
  reads its base branch's. A cache that a PR run
  saves is seen by that PR only. So a cache helps the next PR only when a run on main saved it. Where `push-skip` skips the
  suites on main, save the cache in the daily run or in a small job on main. GitHub does not document what a merge queue run
  can read.
- **Limits.** 10 GB per repo by default. An entry that nobody reads for 7 days goes. Prove a hit in the log of a second PR.
- **npm.** Caching npm's folder does not cover a package whose install script downloads a program. Look for such scripts.
  Where the repo does not use the program, turn the download off in `.npmrc` with that package's own switch, so CI, the
  cloud and an image build all get it. In q_max one unneeded download failed every cloud install.
- **A tool you build** (a compiled Swift or Rust tool): cache it under a key of the OS, the CPU type, the toolchain and the
  pinned source SHA. Read the SHA from the file that holds the pin.
- **apt.** Avoid it where the image has the tool. When you must: skip when the tool is there, set `NEEDRESTART_SUSPEND=1`,
  and give apt its own retries and network timeouts. Cache the `.deb` files by image version, and save them right after the
  install. Judge by the tool's own run, not by apt's exit code.

## Containers

Linux only: a macOS or Windows job cannot use one, so Swift and Xcode work gains nothing from Docker. There are three
separate uses.

**1. A service beside the tests** (`services:`), such as a database. A suite that needs one earns it (decision
`ci-container-earns-its-pull`, leg L1). `snippets.md`, section 22, has the block.

- Pin the image by digest. Match production's version and its extensions.
- Add a health check, or the first step can reach a server that is not ready.
- Pull Docker Hub images through `mirror.gcr.io`: Docker Hub limits pulls with no login.
- Use the image's no-password mode, with the port bound to `127.0.0.1`. Then no password exists to leak, and no other
  machine can reach it.

**2. The job inside an image** (`container:`). Use it only where the measured pull costs less than the setup it
replaces, over 10 or more runs (the same decision, leg L2). Try a setup action plus a cache first. When it passes:

- Pin the image by tag and digest. Fail the build when a tool in it, such as Playwright, differs from the lockfile's.
- Add what the image lacks: `make`, fonts.
- Name `bash` in the shell line. The default shell in a container is `sh`. The hang-stop line also needs `python3` in the
  image.
- For a browser, pass `--ipc=host`.
- A job whose steps all skip still pulls the image. Only a job-level `if:`, or a leg that never starts, saves the pull.

**3. An image the repo ships** (a Dockerfile). No job proves it unless you add one.

- Build it when the Dockerfile or a file it copies changes, on the CPU type it runs on, not by emulation.
- Pin the base image by a digest that covers every CPU type you ship, and each download by SHA-256.
- Run the built image, and wait for the behaviour that matters. A build alone proves little.
- Test against the library versions that the image installs, not the ones on the runner.
- Cache the layers in a registry, or with `type=gha` and one scope per image. The repo's cache limit counts them.
- A deploy refuses a tag that does not exist.

## Releases and secrets

- **Triggers.** A release job runs by hand or from main only. Give it one concurrency group with
  `cancel-in-progress: false`, and no retry step of its own. The group keeps one pending run, so a third release replaces the
  second.
- **Commit.** Main can move while the run waits. Decide whether it ships the commit that started it or main's tip, and
  print the SHA.
- **Where the secret lives.** Put it in a GitHub environment that only main can use, where the plan offers that for the
  repo. Write a key file under `$RUNNER_TEMP` with `umask 077`. Mask each value you derive from a secret. Delete the files in a
  step with `if: always()`.
- **Split the job.** Keep the publish step, which holds the secret, in a job of its own, apart from the install and the
  build. An install script can read a secret in its own job.
- **Scan before you upload.** Before a job uploads or publishes a folder that was built beside a secret, search the folder
  for the secret's value, not its name. A name match fires on help text. Treat a scan that could not read as a hit: `grep`
  exits 2 then. Print the file, never the value. The upload runs only when the scan passed, never on `always()`. Keep the
  artifact a few days.
- **Alarm.** A job that runs only from main has no proof before the merge. Give its red a reader (`ci-alarm`).
