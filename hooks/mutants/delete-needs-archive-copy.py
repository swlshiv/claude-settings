# Mutant rows for the archive-copy delete rule (hooks/guard_push_delete.py _archive_copy_missing; rule archive-push-gates-delete,
# which gates a remote branch delete on an archive copy; decision archive-then-delete-join). A delete of a remote branch with a
# readable head is refused unless the default branch or an archive branch holds that head. Each row breaks that covered check.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("delete-archive: a readable head is never covered, so a delete of a branch merged into the default branch is refused",
     "    return held is not None and held.returncode == 0 and not held.stdout.strip()",
     "    return held is not None and held.returncode == 0",
     "guard", "--delete of a head merged into the default branch is allowed"),
]
