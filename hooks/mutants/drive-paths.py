"""Mutant rows for drive paths (decision mutants-one-file-per-rule): `/c/x` reads as drive C: on Windows only.

Each row breaks one clause of `drive_form` in hooks/guard_core.py. Its last field is a fragment of the one case
label that must go red for the kill to count (mutate_shared.report_verdict)."""

ROWS = [
    ("drive-path: the Windows test is gone, so a real /w/ folder off Windows is read as a drive",
     'if os.name == "nt" and re.match(r"^/[a-zA-Z]/", path):',
     'if re.match(r"^/[a-zA-Z]/", path):',
     "guard", "drive-path: off Windows a /<letter>/ path is a real folder"),
    ("drive-path: no path is read as a drive, so a Git Bash /c/ path on Windows names no real folder",
     'if os.name == "nt" and re.match(r"^/[a-zA-Z]/", path):',
     'if False:',
     "guard", "drive-path: on Windows a /c/ path reads as drive C:"),
]
