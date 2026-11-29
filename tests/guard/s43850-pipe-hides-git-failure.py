# section 43850
FAMILY = "pipe-hides-git-failure"
# A git write whose output is piped, with a later command that runs after that pipeline in the same call, hides
# git's exit status: the pipeline's status is the filter's. The incident (a switch that failed, then a merge on the
# wrong branch) ran this way. Each DENY row is that form. Its refusal names the rule, says the pipe hides git's exit
# status, and names `set -o pipefail` and running the git write alone. The refusal must not name `git switch` or
# `git checkout`, which are forbidden fragments. Each ALLOW row is a form the rule passes: pipefail set earlier, the
# piped write last in the call, a piped git read, a write that is not piped, and text that only mentions the form
# (quoted, heredoc, multi-line, a comment opener inside a string).
# The cwd is PUSHFEAT, a real checkout on `feat` with origin/HEAD naming main, so no verdict reads the real repo. The
# subjects are switch, merge and the other write verbs, not push or commit, so force-push, red-run and conflict-markers
# cannot answer first.
PIPE_RULE = "pipe-hides-git-failure"
PIPE_CWD = PUSHFEAT
PIPE_REMEDY = ("pipefail", "exit status", ALONE)
SWITCH_PIPED = VCS + " switch other 2>&1 | tail -3"
MERGE_MAIN = VCS + " merge origin/main"


def pipe_refuse(name, command):
    """One call whose git write is piped and followed by a later command: refused by this rule, and the reason says why."""
    sh(name, command, "deny", PIPE_RULE, cwd=PIPE_CWD, carries=PIPE_REMEDY)


def pipe_allow(name, command):
    """One call the rule passes: no hidden exit status, so no refusal and no printed text."""
    sh(name, command, "allow", cwd=PIPE_CWD, silent=True)


# DENY rows: the incident form, and each separator that runs a later command after the pipeline.
pipe_refuse("pipe-hides-git-failure: the incident form, a piped switch then a merge after ;",
          SWITCH_PIPED + "; " + MERGE_MAIN)
pipe_refuse("pipe-hides-git-failure: a piped switch then a merge after &&", SWITCH_PIPED + " && " + MERGE_MAIN)
pipe_refuse("pipe-hides-git-failure: a piped switch, then a merge on a new line", SWITCH_PIPED + "\n" + MERGE_MAIN)
pipe_refuse("pipe-hides-git-failure: a piped merge then || true, which reads the filter's status",
          VCS + " merge origin/main 2>&1 | tail -3 || true")
pipe_refuse("pipe-hides-git-failure: the same incident inside bash -c",
          "bash -c '" + SWITCH_PIPED + "; " + MERGE_MAIN + "'")
pipe_refuse("pipe-hides-git-failure: set -o pipefail after the pipeline does not cover it",
          SWITCH_PIPED + "; set -o pipefail; " + MERGE_MAIN)
pipe_refuse("pipe-hides-git-failure: a lone apostrophe in earlier text does not end the scan",
          'echo "don' + "'" + 't"; ' + SWITCH_PIPED + "; " + MERGE_MAIN)
pipe_refuse("pipe-hides-git-failure: a comment opener in earlier quoted text does not end the scan",
          'echo "# note"; ' + SWITCH_PIPED + "; " + MERGE_MAIN)

# DENY rows: the other git write verbs named in the rule. Each is piped, then a later command runs.
for verb in ("rebase origin/main", "cherry-pick HEAD~1", "revert HEAD", "tag v9", "branch new-x", "checkout other"):
    pipe_refuse("pipe-hides-git-failure: git " + verb + " piped, then a later command",
              VCS + " " + verb + " 2>&1 | tail -3; echo done")

# ALLOW rows: pipefail set earlier, so the pipeline's status is git's. The && joins the merge to it.
pipe_allow("pipe-hides-git-failure: pipefail set earlier, the piped switch joined by &&",
           "set -o pipefail; " + SWITCH_PIPED + " && " + MERGE_MAIN)
# ALLOW rows: the piped git write is the last thing in the call.
pipe_allow("pipe-hides-git-failure: the piped merge is the last thing in the call",
           VCS + " merge origin/main 2>&1 | tail -3")
# ALLOW rows: a git read piped, then a later command. A read's exit status is not the incident.
pipe_allow("pipe-hides-git-failure: a piped git log, then a later command", VCS + " log --oneline -3 | head -3; echo done")
pipe_allow("pipe-hides-git-failure: a piped git status, then a later command",
           VCS + " status --short | head -5; echo done")
# ALLOW rows: a git write that is not piped.
pipe_allow("pipe-hides-git-failure: a git switch that is not piped, then a later command", VCS + " switch other; echo done")
# ALLOW rows: the form only mentioned in text. The scanner reads the quotes, the heredoc and the newlines.
pipe_allow("pipe-hides-git-failure: the form inside double quotes", 'echo "' + SWITCH_PIPED + "; " + MERGE_MAIN + '"')
pipe_allow("pipe-hides-git-failure: the form inside single quotes", "echo '" + SWITCH_PIPED + "; " + MERGE_MAIN + "'")
pipe_allow("pipe-hides-git-failure: the form in a quoted heredoc to stdout",
           "cat <<'EOF'\n" + SWITCH_PIPED + "; " + MERGE_MAIN + "\nEOF")
pipe_allow("pipe-hides-git-failure: the form in a multi-line double-quoted string",
           'echo "start\n' + SWITCH_PIPED + "; " + MERGE_MAIN + '\nend"; echo done')
pipe_allow("pipe-hides-git-failure: a comment opener inside quoted text that names the form",
           'echo "# ' + SWITCH_PIPED + '"; echo done')
