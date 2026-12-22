# A shell script that runs a hook-skipping commit is not refused

**What.** Rule `hook-bypass` reads the typed command, its `$( )` texts and the text that `sh -c`, `bash -c`, `eval` and `env -S` run. It does not open a shell script that the call runs by name. So `bash plant.sh` passes when the script holds `git -c core.hooksPath=/dev/null commit`, although the same line typed inline is refused. Incident, 2026-12-21: a session ran `bash plant.sh` in a throwaway clone, and the commit was not refused. Minutes later the same flag typed inline was refused.

**Where.** `hooks/guard_merge.py`, `hook_bypass_hit` and `_hook_events`, called from `hooks/guard.py` with `texts` (built at line 1560). The one script-file reader is `hooks/guard_frozen.py`, `_script_file_hit`, which reads only python and node files, and only for the builder-test check. Read on origin/main b9a5b708503. A direct call of `hook_bypass_hit(["bash plant.sh"])` returns no hit. The inline and `bash -c` forms of the same commit return a hit.

**Decision.** `commit-hook-bypass-refused` (the hook-bypass rule). Its known limits do not name a script run by name.

**Retire.** Closed when `hooks/test_guard_hook_bypass.py` holds a case where `bash <script>`, whose script holds a `git -c core.hooksPath=... commit`, is refused, and the case passes.

Seen: 2026-12-21 x1
