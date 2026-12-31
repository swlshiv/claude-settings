# A container earns its pull only where it pays

## The ruling

73c was typed by the owner in the Mac lane's chat at 17:04 CST, 2026-12-03 ("agreed"), answering the Windows Sim Manager's question 73, which the Mac lane relayed. Option 73c: a CI container (a `container:` or `services:` key on a job) is used only where it pays. It is never a general rule. Option 73c names banchi's `design-check` job as the measured example. This record keeps that job as the case to measure first, not as a proven pass.

## The test

A Linux job earns a container when one of two legs holds. Measure the leg on that job.

- **L1, service:** the job's suite needs a running service, such as a database or a browser grid. Use `services:`. No time test applies.
- **L2, time:** the step "Initialize containers" (the image pull plus start) costs less than the CI steps it removes, and those steps either cannot be cached or still cost more than the pull after caching. Those steps are measured on the best route without a container: a setup action plus a cache, such as `actions/playwright-setup`. Measuring method, from the plan the refuter upheld (not from the owner): count 10 or more runs, and count the skipped runs too. Time both routes back to back under the same machine load (step 1 of the CI hygiene skill).

The test is a before-and-after measure, not a fixed limit. It sets no time target (decision `ci-speed-no-time-targets`, which sets no CI time targets).

## Facts

- Containers need a Linux runner. Job containers and service containers "must use a Linux runner" ([GitHub docs](https://docs.github.com/en/actions/use-cases-and-examples/using-containerized-services/about-service-containers)). A macOS or Windows job cannot use one.
- Each GitHub-hosted runner is a new VM ([GitHub docs](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners)). Single-CPU runners are the exception: they run in a container on a shared VM. Our reading: a new VM starts with no cached image, so each job pays the full pull.
- No claude-settings job passes the test. None needs a service (L1), and none has an L2 measure. None uses `container:` or `services:`. At 2b30960310 (an ancestor of main; the counts match main's tip), 25 of 57 literal `runs-on` lines name macOS or Windows, where a container cannot run. One matrix line picks its OS at run time.
- banchi's `design-check` job: the gain is unproven either way. The container replaced browser and apt installs that cost 13 to 33 s per shard and were the source of mirror-stall hangs (banchi `.github/workflows/checks.yml`, lines 702-704, at banchi origin/main 3d3ef2eebb). A skipped job still pays the pull (same file, lines 664-666). L2 for this job stays unmeasured until both routes run back to back over 10 or more runs.

## Scope

- No probe or check is added. No incident names a needless container. Rule `building-guard-needs-mistake-or-grant` builds a guard against a mistake Claude has made or is likely to make, so it gives no basis for one yet.
- The checkout cut is a separate question. This record does not decide it.

Why: the owner ruled 73c after the plan found no claude-settings job that passes, and found one banchi job that is unmeasured. A container adds a pull to every run it touches, so each job has to pay for it.

Kind: process
Home: skills/ci-hygiene/SKILL.md

Sources:
- https://docs.github.com/en/actions/use-cases-and-examples/using-containerized-services/about-service-containers
- https://docs.github.com/en/actions/concepts/runners/github-hosted-runners
