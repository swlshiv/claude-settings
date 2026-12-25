# Mutant rows for the session send table (hooks/shared_names.py SESSION_SENDS, ruling own-translator-every-family): the
# rules that judge the desktop send and SendMessage (hooks/guard_merge.py).
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ('send-table: the desktop send leaves the table',
     'APP_SENDS = (CLOUD_SEND_TOOL, DESKTOP_SEND_TOOL)',
     'APP_SENDS = (CLOUD_SEND_TOOL,)',
     'guard', 'a desktop lane brief with no Prior work line, in a folder with no git repo, is refused'),
    ('send-table: brief-ids reads the any-line opener on the cloud send only',
     'if tool in APP_SENDS\n                 else',
     'if tool == CLOUD_SEND_TOOL\n                 else',
     'guard', 'a desktop Grant and Task message that names a bare local id is refused'),
    ('send-table: brief-ids reads a SendMessage opener on any line, not the lane brief first line',
     'else lane_brief_first_line(tool_input, "message"))',
     'else any(_BRIEF_OPENER.match(ln) for ln in text.splitlines()))',
     'guard', 'a SendMessage with a role-word opener and an id is allowed'),
    ('send-table: the cloud target-id rule also reads the desktop send',
     'if tool != BRIEF_TOOL or not isinstance(tool_input, dict):',
     'if tool not in APP_SENDS or not isinstance(tool_input, dict):',
     'guard', 'a desktop lane brief with a backed Prior work line passes, and no cloud target rule reads it'),
]
