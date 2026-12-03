# Plan: one browser setup or a container as a second one (question 73)

## Brief, word for word

Your brief is the file C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\playwright-container-route-brief.md. Read it whole and follow it. Read only; write nothing.

## Plan, word for word

I recommend one browser setup: today's shared action. Don't add a container job, not as a second setup and not as a fallback. Your analogy is half right. Your two splits pay because each half runs at a different moment or proves something different. A container job for screenshots would run at the same moment and prove the same thing by a second mechanism.

The brief rests on one false premise: claude-sharables has not switched to the shared action on its main yet. It still runs `--with-deps`. So the smallest build is to land that switch, with no new code in claude-settings. There are no file writes; I read origin/main 4a80e2fe69 of claude-settings and the local origin/main ref of claude-sharables, which I did not fetch.

## Premises
- P1 [read] The shared action runs `install` with no `--with-deps` (the decision and code still say so). Source: actions/playwright-setup/action.yml:52-60; docs/decisions/one-browser-setup-no-apt.md:12,20. Checked 2026-12-03. **Holds.**
- P2 [notes] PR 644, 2026-10-27. Source: brief. Checked never. **Unknown.** The first commit is bb9781ec4e on 2026-10-26, and I made no GitHub call to see the PR number.
- P3 [read] A lockfile pin is required, and the cache key is runner OS + OS id + version + browsers. WebKit and Firefox system libraries are opt-in. Source: pin.sh:32-36; action.yml:46-50,65-88. **Holds.**
- P4 [notes] Run 47176995887; install time 16-57 s, median 24 s, 29 runs. Source: brief. **Unknown**, no GitHub call.
- P5 [read] "claude-sharables now adopts the shared action." **Fails on its origin/main.** claude-sharables/.github/workflows/validate.yml:82-86 still runs `npx playwright install --with-deps chromium` under a 3-minute step cap and a 5-minute job cap (:61). No remote branch is named for the switch.
- P6 [read] No record approves or refuses a container image. A grep of docs/decisions, docs/debts and .github found no `container:` line and no Playwright image. **Holds.**
- P7 [assumed] Font and rendering differences change screenshot verdicts. **Partly holds.**
  - No golden-image compare exists. lint/test_shoot.mjs:189-241 checks brightness, colour count and width.
  - claude-sharables gates on horizontal overflow and a capture count (validate.yml:91-92). Overflow depends on font metrics, so a different image can flip it.
  - Other repos (degen, joyous): **unknown**, no local clone.

## 1. Is the analogy right?
- **Local lint vs CI.** They run at different moments on different machines. lane-lint is the early proof on the lane's machine; CI is the clean-runner proof, and main's run after the merge catches what lint missed (merge-practices M3). The split buys an earlier answer.
- **degen: deploy from the HA Green box, or build the image in CI.** **Unknown.** No record in claude-settings covers it and no degen clone is here. I argue from the structure only. That split pays if the two places serve different moments, such as a device with no CI against a reproducible build.
- **Screenshots in a container.** Same job, same moment, same gate (Chromium renders the page in CI). Only the install method changes. That is a second home for one capability (`building-one-home-per-capability`), and it has no stated reason.
- **Worse, a second platform can disagree with the first on the same commit.** Overflow depends on fonts, so the same page could pass in one setup and fail in the other (`verification-green-proves-only-its-fixtures`). Two setups make the gate less trusted, not faster.

## 2. Costs
- **Shared action, warm cache:** only a presence check (action.yml:52). Time unmeasured.
- **Shared action, cold cache:** 16-57 s (P4, unverified). The checks-shoot job's 3.1-minute runs include it (checks.yml:2016).
- **Image pull:** size and time are unmeasured. The official image carries all three browsers. Hosted runners keep no image cache, so every job pulls it fresh.
- **What must stay in step:**
  - The image tag is a second pin of the lockfile's Playwright version. It needs a check that keeps the two equal. `PW_APT` (lint/compliance_probes.py:750) is silent on a `container:` line, so the probe would have to learn this.
  - Inside the image, the action's cache path (action.yml:49) would do nothing. This assumes the image sets its own browser folder (`/ms-playwright`), which is from memory, not read.
  - `pin.sh:8-25` would key the cache on the image's OS release, not the runner's.
  - A tag that differs from the lockfile makes `install` download anyway, so the image saves nothing.
- **The one real gain of an image:** it fixes the OS release when the runner image moves (the 26.04 `libicudata` case, decision line 11). The cache key already covers that. A cheaper fix is `runs-on: ubuntu-24.04`.

## 3. The failure each setup still has
- **Shared action:** a cache miss plus a slow download from Playwright's own server. The download step (action.yml:53-60) has no cap of its own; only the job cap ends it: 30 min in checks-shoot (checks.yml:2018), 60 in checks-waiting-page (:2072). **No record names a stall like this**, so it is an unmeasured gap, not a build (`building-guard-needs-incident`).
- **Container:** a stalled pull from the image registry. The pull runs before the first step, so only the job cap ends it, and there is no cache to fall back on.
- **The 12-03 incident was the apt step.** The shared action already removes that step (P1).

## 4. Recommendation
**One setup.** The suggested third shape, "a container the shared action picks as a fallback", cannot be built. `container:` is set on the whole job; a step cannot move its own job into a container. A step could `docker run` the image, but that pulls from a registry right after a download has stalled, which is the same kind of failure. A second job is just two setups again. Applying test-practices P6 by analogy: a fallback hides a stall instead of fixing its cause.

Steps, in order:
1. **Land claude-sharables on the shared action**, with a lockfile pin and no `--with-deps`. It is that repo's own lane and the owner checks its plan (decision line 28). Change: validate.yml:79-89, plus a `package.json` and lockfile that pin Playwright. Done when:
   - `python3 lint/compliance_probes.py playwright &lt;claude-sharables root&gt;` prints "in shape - no apt step" (compliance_probes.py:808);
   - the `shots` job is green on that pull request.
2. **Record the ruling** in decision `one-browser-setup-no-apt`: no container image as a second setup. Reasons: same proof at the same moment; font metrics can split the verdict; the tag is a second pin. Reopen if a measured download stall happens, or if a runner image move breaks Chromium (then try pinning `runs-on` first). Done when the records lint passes. This adds no test or merge change, so test-practices and merge-practices add nothing here.
3. **No probe now** for `container: mcr.microsoft.com/playwright`. No session has added one, so there is no incident to guard. If one is built later, it shows red first on a named old commit (test-practices P2) and is tested on a non-Playwright `container:` line that it must allow (P11).

Risks:
- The name "route" is taken in GLOSSARY.md:110 ("route row", hooks/route_rows.json). The record should say "second browser setup" or "container job".
- P4 and run 47176995887 come from the brief only. Read them with a GitHub call before the record quotes them.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\actions\playwright-setup\action.yml
- C:\Users\ShivamSemwal\Clones\claude-settings\actions\playwright-setup\pin.sh
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\one-browser-setup-no-apt.md
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\compliance_probes.py
- C:\Users\ShivamSemwal\Clones\claude-sharables\.github\workflows\validate.yml

Deviations: one read of mine ran a redirect to /tmp, and the guard `readonly-shell-write` refused it, so nothing was written. Also, a background grep timed out; I stopped it, and nothing else is running.

Input Needed:
- Is the claude-sharables switch on an unpushed lane, or still to start?
- Should a GitHub read confirm P2 and P4 before the record cites them?

## The brief file the prompt points at, word for word

# Brief for a Plan agent: one browser setup, or a container as a second route (question 73, Dec 3)

Repo: swlshiv/claude-settings (local checkout C:\Users\ShivamSemwal\Clones\claude-settings, read origin/main; write nothing).

## Task
Decide, with reasons from the code and records, whether CI screenshot jobs across the owner's repos should have ONE browser setup (today's shared action) or TWO routes (the shared action, plus Playwright's prebuilt Docker image as a `container:` job).

## Facts (verify each)
- Decision one-browser-setup-no-apt (PR 644, 2026-10-27): the shared action actions/playwright-setup runs `playwright install <browsers>` with no `--with-deps`; "The runner image already has Chromium's libraries." Reason: `--with-deps` ran past 11 min on a slow apt mirror on 2026-10-26. Probe lint/compliance_probes.py flags `--with-deps`.
- The action needs a lockfile pin of playwright; it caches `~/.cache/ms-playwright` keyed on runner OS, version and browsers; webkit and firefox system deps are opt-in.
- Incident 2026-12-03 in claude-sharables (run 47176995887): its `shots` job used `--with-deps`, the apt part stalled, hit a 3-minute cap; rerun passed. Install step measured there: 16 to 57 s, median 24 s, 29 runs. That repo now adopts the shared action with a lockfile pin, no container.
- No record on main approves or refuses a container image for CI.

## The owner's words (14:12 CST Dec 3, on options 73a no container and 73b container as a second route)
"isnt these options kinda like how degen can run off the HA green a deploy or it can build its image in CI? isn't this also like local linting vs ci checks? don't we always kinda keep this split to prioritize speed? or this is a place where doing both is a bad idea (plan+refute pass please?)"

## Governing rules (root CLAUDE.md)
- building-one-home-per-capability: one home per capability; a duplicate needs a stated reason.
- Item 734: a repo changes to fit a shared tool, never the tool to fit a repo.
- style-measure-before-priority: a cost claim carries its measure.

## What the plan must answer
1. Is his analogy right? In the two-route cases he names (a deploy from a proven green run or an image built in CI; local lint or CI checks), what makes the split pay: do the two routes prove different things, or serve different moments? Does a container route for screenshots have that property, or is it the same proof by a second mechanism?
2. Measured or measurable costs of each route: download time with a warm and a cold cache, image pull time and size, what must stay in step (the Docker tag against the lockfile's Playwright version; fonts and rendering differences between the runner image and the Playwright image, which change screenshot pixels), what the compliance probe and the shared action would need to learn.
3. The failure each route still has (cache miss plus slow CDN; registry pull stall).
4. A recommendation: one route, two routes, or a third shape (for example the container only as a fallback the shared action picks), with the smallest build and the check that proves it.

Report: a plan of at most 60 lines, big rocks only, each claim with its file or record.
