# Mutant rows for critical memory pressure (hooks/guard_load_brake.py, decision machine-load-brake): critical pressure alone stops no
# running agent and no background lint start, and it still refuses a new start and an agent's heavy command that waits for
# nothing. Each row puts one of those back or takes one away. Row shape: (label, old text, new text, target, required case name),
# read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("load-brake critical: critical pressure alone stops a running agent again",
     '    if not load_full(reading, critical=False) + cpu_full(reading):\n        return "", ""\n    if last_commit_call(',
     '    if isinstance(reading, dict) and reading.get("memory_critical") is True:\n'
     '        return LOAD_LANE_FULL_REASON % "memory pressure critical", "memory pressure critical"\n'
     '    if not load_full(reading, critical=False) + cpu_full(reading):\n        return "", ""\n    if last_commit_call(',
     "guard", "an agent's shell, pressure reading critical: allowed, a running agent goes on"),
    ("load-brake critical: a new start passes at critical pressure",
     '    full = load_full(reading)\n    # The owed audit',
     '    full = [text for text in load_full(reading) if text != "memory pressure critical"]\n    # The owed audit',
     "guard", "Agent on darwin, memory 40%, pressure critical: full, refused, names the pressure"),
    ("load-brake critical: an agent's heavy command passes at critical pressure",
     '        ci_only = all(hit in CHECK_COMMANDS for hit in hits)\n        reading = read_load()',
     '        ci_only = all(hit in CHECK_COMMANDS for hit in hits)\n        reading = dict(read_load(), memory_critical=False)',
     "guard", "an agent's 'bin/ci-job checks' at critical pressure, CPU idle: refused, names the pressure; the orchestrator's passes"),
    ("load-brake critical: a background lint start is refused at critical pressure again",
     'def lint_load_hit() -> tuple:',
     'def lint_load_hit() -> tuple:\n'
     '    if read_load().get("memory_critical") is True:\n'
     '        return LOAD_LINT_REASON % "memory pressure critical", "memory pressure critical"\n'
     '    return _lint_load_hit_unmutated()\n\n\n'
     'def _lint_load_hit_unmutated() -> tuple:',
     "guard", "bin/ci-job --lint, background, critical pressure only: the brake reads once and lets it through, and agent-full-lint refuses it"),
]
