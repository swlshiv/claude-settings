Standing brief: triage for {{repo}}.
Grant: <owner words that set up the standing build, as the coordinator relays them>, <time>
Triage brief: {{repo}}. Record branch: {{record_branch}}.

The coordinator starts triage first, with the batch runner, as a trio, before any lane. Its start message names
the repo and the record branch. Its tags are `cs-repo:{{repo}}` and `cs-build:triage`, set by the coordinator at spawn. The coordinator and
triage setup is the grant for making the page. No separate grant is needed.

Start step, at start and after each resume: run `~/.claude/bin/lease take triage`. The lease proves the page-writer role and the roadmap push; the tag only names the session for finding it. If the lease reads `held`, run `~/.claude/bin/lease show triage` and tell the coordinator who holds it; the owner lifts a dead holder's lease. A lane takes `lease/triage` only when no Triage runs.

If `lease take` is refused or prompts, post it to the waiting page (skill `waiting-page`).

## Files

{{files}}

## Rulings

{{rulings}}

## Done-check

The roadmap build (skill `roadmap`) exits 0, with no `stalled step` line, before each publish. This session holds the
triage lease (`~/.claude/bin/lease show triage` names it).

## Report cap

Time: `~/.claude/bin/now-central --full`. Report succinct and kept to the big rocks; the brief that starts you may name a size. Labels in order: Done,
Deviations, Input Needed, Next. Each Done line is BUILT, RECORDED or OTHER. BUILT and RECORDED carry a PR or commit.
