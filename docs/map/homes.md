# Homes

A capability has one home. Read this page before you build a helper, and remold the home with a variant. A second copy needs a stated reason. The concept of prior work has one home: decision `check-before-add`.

## Homes

- starting a child process with no console window — `hooks/_nowindow.py:run`
- stopping a process and all its children — `hooks/_nowindow.py:kill_tree`
- reading a Git Bash `/c/x` path as `C:/x`, on Windows only — `hooks/guard_core.py:drive_form`
- reading whether a pid is running: yes, no or unknown — `hooks/_nowindow.py:pid_running`
- reading a send to a session, by its cloud, desktop or agent tool — `hooks/shared_names.py:session_send`
- telling a page database call by any tool name — `hooks/shared_names.py:is_page_call`
- telling whether this is a cloud session — `hooks/shared_names.py:is_cloud`
- splitting a Bash or PowerShell command into its segments — `hooks/ci_wake.py:shell_segments`
- the model call of a judge hook — `hooks/decision_watch.py:invoke_model`
- the alert a failed judge call adds to a hook's one stdout object — `hooks/decision_watch.py:with_judge_alert`
- reading a JSON value by a dotted path, with a fan-out over a list — `lint/rule_audit.py:_walk`
- listing the copies of claude-settings skills in a child repo — `lint/find_copies.py:find_skill_copies`
- loading the typescript package for the map skill — `skills/plain-english-map/scripts/lib/lazy-typescript.mjs:load`
- running a test command in a copy of an old commit, for a red run or a mutant, removed when the run ends — `bin/red-run`
- exporting a commit's tree into a folder — `hooks/tree_export.py:export_tree`
- setting up a checkout's untracked state from the steps its repo names — `hooks/session_setup.py`
- taking an OS file lock that the system frees when its holder dies — `hooks/file_lock.py:try_lock`
- replacing a file that another process may hold open (Windows) — `hooks/file_lock.py:replace_file`
- storing the lines a handoff write removes, for the next compaction's audit — `hooks/swlshiv_precompaction.py:record_cuts`
- the owner's own words from a transcript, and the handoff quotes of them — `hooks/handoff_extract.py:owner_messages`
- a transcript as marked, readable pages, one line per entry — `hooks/handoff_extract.py:window_pages`
- what is true now for the PRs, page items, jobs and branches a handoff names — `hooks/handoff_facts.py:write_facts`
- the waiting page's database as a session's own `db_list` results hold it — `skills/waiting-page/session_lists.py:read_set`
- reading source text with comments and strings blanked — `skills/plain-english-map/scripts/lib/source-text.mjs:blankCommentsAndStrings`
- taking, giving back and lifting a lease in git — `hooks/lease.py`
- finding Python for a Windows launcher in `bin/`, past the WindowsApps alias — `bin/_py.cmd`
- the list of files that make up the guard set, read by install.sh and the CI scope script — `hooks/guard-set.txt`
- the patterns that read a pick's options, two readers that differ — `hooks/pick_options.py:section_offers_a_pick`
- picking the suites that can catch a mistake in a file of a repository — `lint/shared_picker.py:Repo`

## Code files

- `skills/plain-english-map/scripts/lib/lazy-typescript.mjs` — Loads the `typescript` package for the map skill at its first use, and never at import.
  - The skill pins typescript to 5.9.3. — `package.json: dependencies.typescript = "5.9.3"`
