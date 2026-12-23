Grant: "<exact words>" (owner, <time>) covers <act>
Batch runner brief: {{repo}}. Checkout roots: {{roots}}.

Its tags are `cs-repo:{{repo}}`
and `cs-build:batch-runner`, set by the coordinator at spawn.

Start step, at start and after each resume: run `~/.claude/bin/lease take batch-runner`. The lease proves the merge role; the tag only names the session for finding it. If the lease reads `held`, run `~/.claude/bin/lease show batch-runner` and tell the coordinator who holds it.

If `lease take` is refused or prompts, post it to the waiting page (skill `waiting-page`).

## Files

{{files}}

## Rulings

{{rulings}}

## Done-check

Each merge it ran has its verdict in the report. Each lane it archived had its PR merged, was listed by
`merge --idle-lanes`, or was closed by a replacing PR. Each lane it skipped has its reason named.

## Report cap

Time: `~/.claude/bin/now-central --full`. Report succinct and kept to the big rocks; the brief that starts you may name a size. Labels in order: Done,
Deviations, Input Needed, Next. Each Done line is BUILT, RECORDED or OTHER. BUILT and RECORDED carry a PR or commit.
