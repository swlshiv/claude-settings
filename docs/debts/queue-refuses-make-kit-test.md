# The guard refuses `make kit-test`, which queues itself

- **What.** A `make` call reads as a build, so `make kit-test` is refused though its recipe already runs under `compile-queue run`. `compile-queue run -- make kit-test` passes, as the inner queue call takes no second slot.
- **Where.** `_fg_make_needs_no_queue` in `hooks/guard_stream.py`; the recipe is in `skills/ios-apps/templates/Makefile.tmpl`.
- **Decision.** `machine-load-brake`, the compile queue is required.
- **Retire.** The guard passes a make target that queues itself. No runnable test file exists yet.
