# Mutant rows for rule fix-verifier-clean-merge (hooks/guard_agent_spawn.py, decision pr-review-record).
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("fix-verifier-clean-merge: the tree comparison is dropped, so an edited merge is refused",
     "merge_tree(where, *parents) == (tree, [])",
     "merge_tree(where, *parents) is not None",
     "guard", "fix-verifier clean merge: a merge edited with no clash is allowed"),
    ("fix-verifier-clean-merge: the second parent is not checked against main, so a clean merge of any branch is refused",
     "git_reads.branch_ancestry(where, base, parents[1], hang=hang)[0] is True",
     "True",
     "guard", "fix-verifier clean merge: a clean merge of a branch main lacks is allowed"),
    ("fix-verifier-clean-merge: a pass word no longer makes one reviewed commit enough, so the incident's brief is allowed",
     "if labelled or not targets:",
     "if not targets:",
     "guard", "fix-verifier clean merge: a later pass on a plain commit under a clean merge, the live head short, is refused"),
    ("fix-verifier-clean-merge: the owed line is not read, so an owed fix verifier is refused",
     "or FIX_VERIFIER_OWED.search(brief)",
     "or False",
     "guard", "fix-verifier clean merge: an Owed because line lifts the refusal of two clean merges"),
    ("fix-verifier-clean-merge: an unresolved token is ignored, so the other commits are judged without it",
     'if len(found) != len(tokens) or any(len(f) != 3 or f[1] != "commit" for f in found):\n'
     '        return None\n'
     '    commits = dict(zip(tokens, (f[0] for f in found)))',
     'commits = {t: f[0] for t, f in zip(tokens, found) if len(f) == 3 and f[1] == "commit"}',
     "guard", "fix-verifier clean merge: a commit the checkout lacks is allowed"),
    ("fix-verifier-clean-merge: any pass word labels a reviewed commit, so a lint pass on an unverified fix is refused",
     r'(?<!\bno )(?:round[ \t]+\d|review(?:er)?|fix[ \t]+(?:verifier|check))[ \t]+"',
     '"',
     "guard", "fix-verifier clean merge: a lint pass on a fix nobody verified, under a clean merge, is allowed"),
    ("fix-verifier-clean-merge: a denied pass is read as a pass, so an unverified fix is refused",
     r"(?<!\bno )(?:round",
     "(?:round",
     "guard", "fix-verifier clean merge: a brief that says no fix verifier passed on the fix is allowed"),
    ("fix-verifier-clean-merge: an agent's worktree name and a UUID are read as commits, so either one lifts the refusal",
     'FIX_VERIFIER_NOT_COMMITS.sub(" ", brief)',
     "brief",
     "guard", "fix-verifier clean merge: an agent's worktree path and a session id beside the two heads do not lift the refusal"),
]
