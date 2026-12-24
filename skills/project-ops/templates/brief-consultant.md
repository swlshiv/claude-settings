Grant: "<exact words>" (owner, <time>) covers <act>
Consultant brief: {{topic}}. Plan file: {{plan_file}}.

The consultant is not a tier: the owner starts it, and no coordinator sets its tag `cs-build:consultant`. The Stop report guard reads no tag, this one included.

Start step, at start and after each resume: run `~/.claude/bin/lease take consultant`. The lease, not the tag, proves the standing role, which merges pull requests, and it has no expiry. If the lease reads `held`, run `~/.claude/bin/lease show consultant` and tell the owner who holds it.

If `lease take` is refused or prompts, post it to the waiting page (skill `waiting-page`).

## Files

{{files}}

## Rulings

{{rulings}}

## Done-check

Each ruling it heard is sent to triage.

## Report cap

Time: `~/.claude/bin/now-central --full`. Report succinct and kept to the big rocks; the brief that starts you may name a size. Labels in order: Done,
Deviations, Input Needed, Next. Each Done line is BUILT, RECORDED or OTHER. BUILT and RECORDED carry a PR or commit.
