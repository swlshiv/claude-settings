# Mutant rows for the pr-close-needs-reason rule (hooks/guard_pr_close.py, decision pr-close-needs-reason).
# A close of a pull request with no reason line is refused on seven routes. Each row breaks one of them.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

_VERBS = '(["pr", "close"], ["issue", "close"], ["api"])'

ROWS = [
    ("pr-close-needs-reason: `gh pr close` is not judged, so a close with no reason line is allowed",
     '(["pr", "close"], ["issue", "close"], ["api"])',
     '(["issue", "close"], ["api"])',
     "guard", "gh pr close of a pull request with no comment is refused"),
    ("pr-close-needs-reason: `gh issue close` is not judged, so it closes a pull request with no reason line",
     '(["pr", "close"], ["issue", "close"], ["api"])',
     '(["pr", "close"], ["api"])',
     "guard", "gh issue close of a pull request with no comment is refused"),
    ("pr-close-needs-reason: a REST PATCH to closed is not read as a close",
     'if not found or method != "PATCH":',
     'if not found or method == "PATCH":',
     "guard", "gh api PATCH pulls of a pull request with no comment is refused"),
    ("pr-close-needs-reason: the state in an --input file is not read, so a PATCH by file is allowed",
     'states.append(str(data.get("state")))',
     'pass',
     "guard", "gh api PATCH pulls with an --input file of a pull request with no comment is refused"),
    ("pr-close-needs-reason: a GraphQL close is allowed",
     'if found == ("graphql",):\n                _refuse(',
     'if False:\n                _refuse(',
     "guard", "gh api graphql closePullRequest is refused"),
    ("pr-close-needs-reason: the connector's update_pull_request close is not judged",
     'key, issue_form = "pullNumber", False',
     'return',
     "guard", "the connector update_pull_request closing a pull request with no comment is refused"),
    ("pr-close-needs-reason: the connector's issue_write close is not judged",
     'key, issue_form = "issue_number", True',
     'return',
     "guard", "the connector issue_write closing a pull request with no comment is refused"),
]
