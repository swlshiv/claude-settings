# Brief for a Plan agent: containers in CI in general, across all the owner's repos (Dec 3)

Read only; write nothing; start no heavy command (the PC is loaded). Repos: swlshiv/claude-settings (local checkout C:\Users\ShivamSemwal\Clones\claude-settings, read main) and the owner's other repos as local clones under C:\Users\ShivamSemwal\Clones\ (read their .github/workflows and Dockerfiles only; never print secrets; grep narrow paths and exclude .claude/worktrees folders).

## Why this brief exists
An earlier plan (file playwright-container-route-plan.md in this folder, with its refuter's verdict in the session) judged ONE narrow case: Playwright's prebuilt image for CI screenshot jobs. It said one browser setup, no container. The owner then said (14:39 CST Dec 3), word for word:
"did you evaluate containers on such a narrow object only? i was asking about containerizing in general via CI -- and was the scope just this levle? and not across all the repos?"
His earlier words (14:12 CST): "isnt these options kinda like how degen can run off the HA green a deploy or it can build its image in CI? isn't this also like local linting vs ci checks? don't we always kinda keep this split to prioritize speed? or this is a place where doing both is a bad idea (plan+refute pass please?)"
So the real question is wider: should CI jobs across his repos run in containers (prebuilt or repo-built images) as a general way of working, where, and where not.

## Context to verify, not to trust
- His Windows PC is overloaded by local test runs (16.8 of 24 cores busy at 14:08 CST Dec 3; antivirus scans every process start). He is moving work to GitHub CI to lighten it ("the goal is just lightening device load + overall speed gains", relayed from another session, 13:40 CST).
- Decision one-browser-setup-no-apt (claude-settings main): one shared browser setup, no apt step. Decision private-repos-no-ci: private repos ran no hosted jobs; the owner called it stale today and may delete its ruling. Decision shared-savings-mandate: capabilities shared across repos live in claude-settings (actions/, lint/).
- CI install steps cost time on every run (for example claude-sharables' browser install: 16 to 57 s, median 24 s, 29 runs, from that repo's workflow comment; verify).
- GitHub-hosted runners keep no Docker image cache between jobs (verify from GitHub's docs if you rest on it); Windows and macOS jobs cannot use `container:` (verify).

## What the plan must answer
1. Census: for each repo with workflows, list its CI jobs by what they spend time on before the real work starts (toolchain installs, apt, npm ci, pip, browser, Xcode or Excel needs), with measured step times where a workflow comment, record or note gives one; mark unmeasured otherwise. Which jobs are Linux (a container is possible) and which are Windows or macOS (not possible)?
2. Where a container would pay: jobs whose setup is slow, flaky or drifts with the runner image; jobs that should match a production or deploy image (degen's deploy, his example); dev containers that make local and CI the same. Where it would not: jobs where it is the same proof by a second mechanism, jobs on Windows or macOS, jobs whose setup is already cached.
3. The shapes available, with cost and upkeep for each: (a) `container:` with a public prebuilt image pinned by digest; (b) one shared image built by claude-settings and pulled by every repo (registry, rebuild trigger, pin, who updates); (c) a per-repo image built in CI and cached (GHCR, layer cache); (d) no containers, shared setup actions with caches (today's way). Include the money side for private repos (Actions minutes and package storage under the org budget) as measured or unmeasured.
4. His analogy: when do two ways of running the same thing pay (speed now, proof later), and when do they split the verdict? Give the rule in one or two sentences that a session could apply to a new case.
5. A recommendation per kind of job, the smallest first step that can be measured before and after (name the measure), and which existing decision records would change.
6. What must not be claimed without a measure.

Report: a plan of at most 80 lines, big rocks only, each claim with its file and line or marked unmeasured.
