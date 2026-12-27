# Lane `lane/upload-keeps-green`: an upload that only keeps a measurement never turns a job red

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The fault.** banchi merge queue run 52019840116, Dec 26, 2026: the tests of job "design-check (6)" passed, then GitHub's artifact service did not answer ("Failed to CreateArtifact: ... Request timeout"), the upload step failed, and the queue threw out a pull request whose cases were all green. banchi mends its own two steps.

**The same shape here:** actions/mutation-report/action.yml, step "Upload the logs". Other repos run that action at `@stable`, so a dead artifact service turns their job red after the report itself is done.

**The work.**
1. `continue-on-error: true` on that step. First prove from GitHub's own docs that a composite action's step takes that key, and that the step above it (which ends with the report's own exit code) still decides the job. The report's red stays red.
2. A newer actions/upload-artifact, by its full commit id with the version in a comment: v4.6.2 targets Node 20, which GitHub deprecates. Read its changelog. Check that `overwrite`, `if-no-files-found` and the name keep their meaning, and that whatever downloads the artifact can read it (search for download-artifact in this repo and in the six child clones).
3. Skill ci-hygiene: one sentence where it speaks of uploads or of what a queue run may depend on: a step that only keeps a measurement, a trace or a log for later takes `continue-on-error: true`; a step whose file a later job needs does not, and whoever reads such a file treats a missing one as missing, never as zero. Snippet 23 (skills/ci-hygiene/snippets.md) runs on a red job only, so it stays, but its pinned version line follows point 2.

**Files.** actions/mutation-report/action.yml and its suite, skills/ci-hygiene/SKILL.md, skills/ci-hygiene/snippets.md.

**Done when:** a case is red before and green after: every upload step of the shared actions that keeps a measurement carries the key, read from the action files, with no copied list; a control shows that the report step does not carry it.
