# The session-start refresh lock has no owner id

**What.** The SessionStart refresh holds a lock directory in the config dir. Cases 80 and 81 of `merge/test_install_from_main.sh` cover a held lock, the stale clear after 10 minutes and the lock removed at exit, and the waits in cases 34 and 78 cover the lock at exit. A held start now writes one install-log line. A killed child still leaves the lock for up to 10 minutes. The exit `rmdir` has no owner id, so a child that outlives 10 minutes can remove a newer start's lock.

**Where.** `settings.json`, the SessionStart startup|resume refresh command; `merge/test_install_from_main.sh`.

**Decision.** merge-reinstalls-from-main (the pin follows local main and is reinstalled after each merge).

**Retire.** The lock carries its owner's id, and only the owner removes it.
