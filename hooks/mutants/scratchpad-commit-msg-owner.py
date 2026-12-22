"""Mutant rows for the stdin message of the scratchpad-commit-msg-owner rule (decision mutants-one-file-per-rule).

Each row breaks one clause of hooks/guard_cite.py. Its last field is a fragment of the one case label that
must go red for the kill to count (mutate_shared.report_verdict)."""

ROWS = [
    ("scratchpad-commit-msg-owner: a redirect into stdin is not judged",
     "messages = [[_redirect_file(stdin)]]",
     "messages = []",
     "guard", "scratchpad-message: an agent's stdin message of a scratchpad file, a redirect into -F -, is refused"),
    ("scratchpad-commit-msg-owner: a pipe into stdin is not judged",
     "messages = [_reader_files(segments[source])]",
     "messages = []",
     "guard", "scratchpad-message: an agent's stdin message of a scratchpad file, a cat pipe, is refused"),
    ("scratchpad-commit-msg-owner: the first stdin redirect wins",
     "        found = _STDIN_OPERATOR.match(tokens[at])\n        if found:",
     "        found = _STDIN_OPERATOR.match(tokens[at])\n        if found and stdin is None:",
     "guard", "scratchpad-message: an agent's stdin message of a scratchpad file, the last of two stdin redirects, is refused"),
    ("scratchpad-commit-msg-owner: || reads as a pipe",
     'if ends[at] != "|":',
     'if ends[at] not in ("|", "||"):',
     "guard", "scratchpad-message: an agent's a cat before ||, which is no pipe is allowed"),
]
