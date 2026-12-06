# The bare-gh scanner misses common start forms

- **What.** `bare_gh_starts` in the GhStartsResolve test does not see a `gh` start when the argv is held in a variable. It also misses `[os.environ.get(X) or "gh", ...]`, a call through `_nowindow.run_text(["gh", ...])` (the one-home helper), and `os.system` or shlex strings. It flags `gh = shutil.which("gh") or "gh"` followed by `run([gh, ...])`, which is a false alarm. The PR 4169 round 1 reviewer probed each form. An argv variable and `run_text` are forms Claude writes in normal work, so a new bare start can pass the check.
- **Where.** `hooks/test_nowindow.py`, class `GhStartsResolve`, function `bare_gh_starts`.
- **Decision.** `bare-bash-on-windows-can-resolve-to-the-wsl-stub` (every non-test gh start goes through resolve_program).
- **Retire.** The scanner follows a name bound to a list whose first element is the literal `"gh"` into a subprocess or `run_text` call. It also counts `run_text`. It does not flag a name bound to a resolver result. Each form gets a fixture case in `hooks/test_nowindow.py`.
