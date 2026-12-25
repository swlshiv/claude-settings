# Mutant rows for the archive-copy delete rule (hooks/guard_push_delete.py _archive_copies_missing; rule archive-push-gates-delete,
# which gates a remote branch delete on an archive copy; decision archive-then-delete-join). A delete of a remote branch with a
# readable head is refused unless the default branch or an archive branch holds that head. Each row breaks that covered check.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("delete-archive: a readable head is never covered, so a delete of a branch merged into the default branch is refused",
     "        if held is not None and held.returncode == 0 and not [ref for ref in held.stdout.split() if ref not in gone]:",
     "        if held is not None and held.returncode == 0:",
     "guard", "--delete of a head merged into the default branch is allowed"),
    # The deleted ref counts as a copy of its own head, so a delete of archive/lone-archived, whose head is on no other ref, is allowed.
    ("delete-archive: the deleted ref counts as its own copy, so a delete of archive/lone-archived is allowed",
     "if ref not in gone]",
     "]",
     "guard", "--delete of archive/lone-archived, whose head is on no other ref, is denied"),
    # A twin pair (two names that share one head and go in one delete) has no copy once the delete removes both names. This row
    # keeps only the last name each delete removes, so the other twin reads as covered by its twin and the pair is allowed.
    ("delete-archive: a delete keeps only its last name, so a twin pair is allowed",
     "deleted.setdefault(key, set()).add(name)",
     "deleted[key] = {name}",
     "guard", "--delete of archive/twin-a and archive/twin-b, one head on no other ref, is denied"),
    # The refusal prints a push whose source is origin/<name>. Read as a branch of that name, the printed line is refused.
    ("delete-archive: an origin/ source is not read as its branch, so the printed line is refused",
     'return {source.removeprefix("origin/")}',
     'return {source}',
     "guard", "the line the refusal prints, filled in, passes the guard"),
]
