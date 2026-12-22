# Spellings that skip the required compile queue

- `red-run.cmd <sha> -- <test>` and `python3 bin/red-run <sha> -- <test>` give no hit from `queue_required_hits` in `hooks/guard_stream.py`. No doc, agent or skill tells a session to write either.
- `stdbuf -oL <test>` and `unbuffer <test>` give no hit either.
- Decision: `machine-load-brake`, the compile queue is required.
