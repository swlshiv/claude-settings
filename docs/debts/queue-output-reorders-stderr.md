# A queued run's output arrives after its error lines

- **What.** Under `compile-queue run -- <command> 2>&1`, the command's stderr arrives at once and its stdout up to 0.5 s later, so the lines of the two arrive out of order.
- **Where.** `HangWatch` in `hooks/compile_queue.py`: stdout is a temp file copied on at each wait step, and stderr is the run's own. Sending stderr to the file too would count a `verdict` beat as output and hide a hung step.
- **Decision.** `hang-stop`, a subprocess stops on a hang.
- **Retire.** A queued run keeps the order of the two streams and still judges a hang by stdout and CPU. No runnable test file exists yet.
