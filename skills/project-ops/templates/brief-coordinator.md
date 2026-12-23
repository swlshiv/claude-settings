Grant: "<exact words>" (owner, <time>) covers <act>
Coordinator brief: {{repo}}. Standing build: {{build}}.

It tags itself `cs-repo:{{repo}}` and `cs-build:coordinator`.

Start step, at start and after each resume: run `~/.claude/bin/lease take coordinator`. The lease proves the standing role, which merges pull requests; the tag only names the session for finding it. If the lease reads `held`, run `~/.claude/bin/lease show coordinator` and tell the owner who holds it.

If `lease take` is refused or prompts, post it to the waiting page (skill `waiting-page`).

## Files

{{files}}

## Rulings

{{rulings}}

## Done-check

Each lane it started has a report that it has read. Each finished session it started is archived, or is a pull-request lane the batch runner archived after its merge. The roadmap
build (skill `roadmap`) exits 0, with no `stalled step` or `ready over limit` line.

## Report cap

Time: `~/.claude/bin/now-central --full`. Report succinct and kept to the big rocks; the brief that starts you may name a size. Labels in order: Done,
Deviations, Input Needed, Next. Each Done line is BUILT, RECORDED or OTHER. BUILT and RECORDED carry a PR or commit.
