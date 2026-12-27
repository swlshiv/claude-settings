# Strict reads no console window that a child's tool opens

- **What.** The rule: A helper program that a hook, mod or tool starts opens no console window. A breach that passes today: A child's tools/sync.py calls subprocess.run(['git', ...]) with no flag and pops a window on the owner's Windows machine. Not settled: whether the rule binds a child repo in this form.
- **Where.** lint/check_no_window_spawn.py; decision spawns-use-no-window.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Run it in strict on the child over all tracked Python and JS, with the child's own way of passing the flag accepted. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 19
