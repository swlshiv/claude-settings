# Mutant rows for the brief-dead-name rule (hooks/guard_brief.py brief_dead_name_check, decision lane-brief-from-step):
# a start that names a step or ruling that does not exist is refused.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ('brief-dead-name: the check finds a dead name and returns no refusal',
     '    return BRIEF_DEAD_NAME_REASON % (line, name, place, closest), name',
     '    return None',
     'guard', 'brief-dead-name: builder brief whose Step line names no step is denied'),
]
