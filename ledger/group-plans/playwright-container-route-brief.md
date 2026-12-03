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
