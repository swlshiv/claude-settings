"""Mutant rows for the compaction-audit helper command (decision precompact-handoff). Each row widens what
reread_check.audit_helper_allows takes, so a call that runs something other than the installed helper gets through.

The last field is a fragment of the one case label that must go red for the kill to count
(mutate_shared.report_verdict)."""

ROWS = [
    ("compaction-audit: the install folders are matched on the spelled path, so a link leads out of them",
     "    if not real.startswith(root):",
     "    real = os.path.normcase(os.path.abspath(script))\n    if not real.startswith(root):",
     "guard", "audit path: control, generations: a symlink that leads out of an install folder stays refused"),
    ("compaction-audit: a helper path with no file there is allowed",
     "    if not os.path.isfile(script) or not _AUDIT_CONFIG_DIR:",
     "    if not _AUDIT_CONFIG_DIR:",
     "guard", "audit path: control, copies: an earlier install whose file is gone stays refused"),
    ("compaction-audit: any hooks folder under the config folder counts as an install's",
     "    return any(len(parts) == len(folder) + 1",
     "    return \"hooks\" in parts[:-1] or any(len(parts) == len(folder) + 1",
     "guard", "audit path: control, copies: a path outside the install folders or another script stays refused"),
    ("compaction-audit: any script in an install folder is allowed",
     "    if parts[-1] != os.path.normcase(_AUDIT_NAME):",
     "    if not parts[-1]:",
     "guard", "audit path: control, copies: a path outside the install folders or another script stays refused"),
]
