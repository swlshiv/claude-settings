# A wrapped test run slips past the required compile queue

- **What.** A build or a test started through `red-run <sha> -- <cmd>` or `caffeinate <cmd>` gives the guard no hit. It runs outside the compile queue, and the guard neither refuses nor counts it.
- **Where.** `queue_required_hits` in `hooks/guard_stream.py`: neither word is read through.
- **Decision.** `machine-load-brake`, the compile queue is required.
- **Retire.** The guard reads both wrappers through to the command they run. No runnable test file exists yet.
