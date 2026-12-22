# One shared function switches every tool's output to UTF-8

## The ruling

The owner wants one shared function for the UTF-8 switch of a tool's output streams, across all tools. The brief of lane `utf8-one-home` relays this on 2026-12-21. The owner's own earlier words are in no record or transcript this lane could search (unchecked beyond the repo, `bin/item-search --prior-work` and `~/.claude/projects` for claude-settings).

- The one home is `force_utf8_streams(errors=None, stdin=False)` in `hooks/utf8_streams.py`. It switches stdout and stderr, and stdin when asked, to UTF-8. It never raises. `errors="replace"` is for a tool that prints text it did not write, such as a child's output or a file. `None` keeps the stream's own error mode, which the guard and the hooks want.
- `hooks/guard_core.py` re-exports it as `_force_utf8_streams`, its old private name.
- No file under `bin/`, `hooks/`, `lint/` or `merge/` calls `reconfigure(encoding=...)`, `reconfigure(errors=...)` or `reconfigure(**...)` itself.
- Every Python entry point under `bin/` calls the function. A standalone shim that imports no repo code (`bin/merge`) carries `# utf8-home: <reason>` instead.

Why the gap happened: the function began as a private name inside the guard, written for refusal text (2026-09-09). The tools came later and each fixed its own crash on the spot: `bin/mail` wrote, in a comment, "guard_core's helper is private and covers stdout and stderr only". No rule or check said "reuse it", and `bin/red-run` never met the crash until a q_max session ran node's check marks through a cp1252 pipe.

Protected by `lint/check_one_utf8_home.py` (run by `lint/test_one_utf8_home.py` and the CI step "One-home UTF-8 check"), `hooks/test_utf8_streams.py`, and the cp1252 case in `lint/test_red_run.py`.

## Limits

- Not scanned: a switch through an alias, a stream wrapped by `io.TextIOWrapper`, and Python outside `bin/`, `hooks/`, `lint/` and `merge/` (`janitor/`, `skills/`, `actions/`). `actions/excel-checks` sets `errors="backslashreplace"` on stdout itself.
- `merge/`: each file there with a top-level `__main__` guard (`merge.py`, `launch.py`, `combine_train.py`, `repaired_merges.py`) calls the function with `errors="replace"`, as a bin entry point does, and the check scans it. `say()` has no escape of its own: a name outside cp1252 reaches the pipe as UTF-8, which the tool's readers decode as UTF-8. Its case is `ClaudeMdFlag` in `merge/test_merge.py`.
- Rule 2 reads a call in the file, not that it runs before the first print.

Kind: process
Home: hooks/utf8_streams.py
