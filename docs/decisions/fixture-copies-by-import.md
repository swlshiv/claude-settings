# A fixture copies a tool by its imports, never by a typed list

## The ruling

A test that copies a tool into a scratch tree copies the tool and every repo module it imports, found by the import walk. It types no module name. The owner's frame (decision `copied-lists-fail`, 2026-12-16: anything that can be derived is derived; rules `building-one-home-per-capability` and `building-allow-list-is-the-constant`): a hand-kept list of a tool's imports is a copy of the tool's own import lines, and it drifts the day the tool gains an import.

The act: `copy_closure(dest_root, entries, folders, data, root)` in `testing/tracked_tree.py`. It copies `entries` and the closure of their imports under `folders` (the folders the tool puts on its sys.path), with modes. `data` names files that no import reaches (a JSON the tool reads, a workflow). An absent entry or data file raises, so a copy never runs short.

## The one walk

`import_closure`, `imported_names` and `repo_module` in `hooks/pin_files.py` are the one import walk of the repo. There were three walks: `hooks/pin_files.py` (top-level names, `lint/` and `hooks/` only), `lint/test_ci_scope.py` (dotted names, packages, by-name imports) and `lint/test_guard_inputs.py` (a copy of the second). The walk keeps the richest rules: `import a.b`, `from a import b` where `b` is a module, a string given to `importlib.import_module` or `__import__`, a package's `__init__.py`, an import at any depth, and each package on the way to `a.b`. A name counts only when it resolves under the caller's `folders`. The scope tests and the guard-inputs test call it. `import_time_closure` in `lint/test_ci_scope.py` is a different walk (only imports that run at load) and stays; it calls the same name reader.

## The mistake and the harm

The mistake, read on PR 5227: `bin/verdict` gained `hooks/utf8_streams.py`, and `successor_tree` in `lint/test_ci_scope.py` copied `bin/verdict` plus a typed list of its imports. Ten cases went red in CI until one line was added. About nine test files copy `hooks/shared_names.py` by name the same way. The harm: each such fixture is found one CI run at a time, after the change that broke it.

## Not covered

- A tool that loads a module by a computed path (no string literal) is read by no walk. A fixture names that module in `entries` or `data`.
- A load by a literal path (`lint/_transcript.py` loads `hooks/shared_names.py`) is no import: the walk misses it, so the fixture names the file in `data`. `hooks/test_session_start.py` `make_clone` and `actions/push-skip/test_action.sh` keep their typed copy for this reason (the shell fixture has no Python walk).
- Fixtures that copy a module under test on purpose with a stub beside it (`hooks/test_call_judge.py`, `hooks/test_hook_text.py`, `hooks/test_limits.py`, `hooks/test_local_time.py`, `hooks/test_handoff_wave2.py`, `hooks/test_mutate_shared.py`, and the rest of the literal copy sites of a `.py` name: 43 `shutil.copy` lines in 22 test files and 5 `cp` lines in 3 shell tests, measured by `git grep -E 'shutil\.copy(2|file)?\(.*\.py'` and `git grep -E 'cp .*\.py'` over the test folders at main 9035e2aa99, Dec 22, 2026) are left as they are. Moving them is a later pull request, one fixture at a time, each on its own red-then-green case.
- No check forbids a hand copy: `git grep -n -E 'shutil\.copy|hand copy|copies a module' -- 'lint/check_*.py'` finds no line, at main acf23839ee, Dec 22, 2026. A scan for a test that copies a module by name finds the sites above, and most are right (a copy with a stub, a copy of a leaf module). A scan cannot see which copies lack an import, and a baseline of the allowed ones would be a hand-kept list (`copied-lists-fail`). The runtime form is the helper itself: a fixture that uses it cannot go short. If a hand copy fails CI again, that incident is the case for a check (rule `building-guard-needs-mistake-or-grant`).

Kind: process
Home: testing/tracked_tree.py
