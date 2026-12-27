# Mutant rows for the run-cancel rule (hooks/guard_run_cancel.py, decision run-cancel).
# A cancel of a CI run is refused by three conditions and passes on a failed jobs read. Each row breaks one of them.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("run-cancel: the in-flight step window is never open, so a job whose step ended 37 s before the cancel is allowed",
     "if ends and now - max(ends) < window:",
     "if ends and now - max(ends) < timedelta(0):",
     "guard", "whose next step began 24 s before it, is refused"),
    ("run-cancel: the default-branch refusal is off, so a run on the default branch with its last step 2 h old is allowed",
     'if job.get("head_branch") in defaults:',
     "if False:",
     "guard", "its last step 2 h old, is refused"),
    ("run-cancel: the all-completed refusal is off, so a run whose every job is completed is allowed",
     'if all(job.get("status") == "completed" for job in jobs):',
     "if False:",
     "guard", "every job is completed, is refused"),
    ("run-cancel: a failed jobs read is refused, so a cancel the guard could not read is refused as well",
     '        print(RUN_CANCEL_WARNING % cap_safe(why, 120), file=sys.stderr)\n        return isinstance(why, HungCause)',
     '        guard_core.refuse(tool, "deny", "run-cancel", "the jobs read failed", "cancel run %s: the jobs read failed" % run)',  # glossary-ok: "deny" is the hook API's decision value, which the guard emits
     "guard", "the jobs read fails, is allowed"),
]
