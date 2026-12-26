# Mutant rows for a shell call read the same in Bash and PowerShell (hooks/shared_names.py SHELL_TOOLS,
# hooks/guard_merge.py _merge_tool_call, hooks/ruling_home.py _written_names), ruling own-translator-every-family.
# The part's sites in lint/report_guard.py and hooks/route_match.py have no mutate target.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("shell-call-both-shells: the shell tool names hold Bash alone",
     'reads it from each of them.\nSHELL_TOOLS = ("Bash", "PowerShell")',
     'reads it from each of them.\nSHELL_TOOLS = ("Bash",)',
     "guard", "shared tree: from the PowerShell tool as well"),
    ("shell-call-both-shells: merge.cmd is not read as the merge tool",
     'return ("", rest) if word in ("merge", "merge.cmd") else None',
     'return ("", rest) if word == "merge" else None',
     "guard", "merge.cmd 12 --confirm is refused when lease/coordinator is free"),
    ("shell-call-both-shells: a PowerShell write of the memory folder is not read",
     'elif name in SHELL_TOOLS:',
     'elif name == "Bash":',
     "ruling", "powershell_specific: blocks"),
]
