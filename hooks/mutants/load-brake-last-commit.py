# Mutant rows for the heredoc message of a stopped agent's last commit (hooks/guard_load_brake.py _without_message_heredocs, decision
# machine-load-brake, "The last commit"). Each row drops one check. Row shape: (label, old text, new text, target, required case name),
# read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("last commit: a comment hides a heredoc", ' or "#" in before', '', "guard", "the last-commit reader takes only git add and git commit"),
    ("last commit: a heredoc with no quote on its word runs its text",
     """        if not head["quote"] and re.search(""", """        if False and re.search(""", "guard", "the last-commit reader takes only git add and git commit"),
    ("last commit: a heredoc message is refused again",
     """    command = _without_message_heredocs(command)\n""", "", "guard", "the last-commit reader takes only git add and git commit"),
]
