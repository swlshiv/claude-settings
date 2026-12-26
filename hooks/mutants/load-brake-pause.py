# Mutant rows for the pause at CPU Full (hooks/guard_load_brake.py full_machine_hit and wait_out_full_cpu, decision machine-load-brake,
# "Pause in place"). Each row drops one rule of the pause. Row shape: (label, old text, new text, target, required case name), read by
# hooks/mutate_shared.py folder_files.

ROWS = [
    ("load-brake pause: a full CPU stops the agent at once again",
     '    if cpu and not other and cpu_hold_seconds():', '    if False:',
     "guard", "the pause: an agent's shell at CPU Full waits, then runs when the CPU is under Full"),
    ("load-brake pause: full memory waits too",
     '    if cpu and not other and cpu_hold_seconds():', '    if cpu and cpu_hold_seconds():',
     "guard", "the pause: CPU and memory both Full stop the agent at once"),
    ("load-brake pause: memory that filled during the wait is not read",
     '        if fell and not other:', '        if fell:',
     "guard", "the pause: memory that fills during the wait stops the agent as today"),
    ("load-brake pause: the wait has no end",
     '                     limit_s=cpu_hold_seconds(), read_critical', '                     limit_s=9 * cpu_hold_seconds(), read_critical',
     "guard", "the pause: a CPU that stays Full is refused after 420 s, with the word to send the call again"),
    ("load-brake pause: critical memory pressure holds the call",
     'read_critical=lambda: False, judge=judge)', 'read_critical=lambda: latest.get("memory_critical"), judge=judge)',
     "guard", "the pause: critical memory pressure holds no call once the CPU is under Full"),
    ("load-brake pause: the wait judges the Busy limit",
     '_load_value(latest, "cpu_full_limit"), "full-cpu"', '_load_value(latest, "cpu_limit"), "full-cpu"',
     "guard", "the pause: an agent's shell at CPU Full waits, then runs when the CPU is under Full"),
    ("load-brake pause: a time-out runs the call",
     '    except CpuWaitTimeout:\n        return False\n    return True\n\n\ndef full', '    except CpuWaitTimeout:\n        return True\n    return True\n\n\ndef full',
     "guard", "the pause: a CPU that stays Full is refused after 420 s, with the word to send the call again"),
]
