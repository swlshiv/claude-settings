Grant: "<exact words>" (owner, <time>) covers <act>
Triage brief: {{repo}}. Record branch: {{record_branch}}.

Start step, at start and after each resume: run `~/.claude/bin/lease take triage`. The lease proves the page-writer role and the roadmap push, and lets another session find it. Write steps and rulings with `~/.claude/bin/roadmap-write` (`--help` lists the verbs; `push-export` pushes an export's commits). An agent commits and pushes each other record file: the guard refuses your own hand push. If the lease reads `held`, run `~/.claude/bin/lease show triage` and tell the coordinator who holds it; the owner lifts a dead holder's lease.

If `lease take` is refused or prompts, post it to the waiting page (skill `waiting-page`).

## Files

{{files}}

## Rulings

{{rulings}}

## Done-check

The roadmap build (skill `roadmap`) exits 0, with no `stalled step` line, before each publish. This session holds the
triage lease (`~/.claude/bin/lease show triage` names it). On a moved repo, the publish is the status commit of skill `roadmap`, "Publish the roadmap block".

## Report cap

Time: `~/.claude/bin/now-central --full`. Report succinct and kept to the big rocks; the brief that starts you may name a size. Labels in order: Done,
Deviations, Input Needed, Next. Each Done line is BUILT, RECORDED or OTHER. BUILT and RECORDED carry a PR or commit.
