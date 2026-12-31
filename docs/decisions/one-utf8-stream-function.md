# One shared function switches every tool's output to UTF-8

## The ruling

The owner wants one shared function for the UTF-8 switch of a tool's output streams, across all tools. The brief of lane `utf8-one-home` relays this on 2026-12-21. The owner's own earlier words are in no record or transcript this lane could search (unchecked beyond the repo, `bin/item-search --prior-work` and `~/.claude/projects` for claude-settings).

- The one home is `force_utf8_streams(errors=None, stdin=False)` in `hooks/utf8_streams.py`. It switches stdout and stderr, and stdin when asked, to UTF-8. It never raises. `errors="replace"` is for a tool that prints text it did not write, such as a child's output or a file. `None` keeps the stream's own error mode, which the guard and the hooks want.
- `hooks/guard_core.py` re-exports it as `_force_utf8_streams`, its old private name.
- No tracked Python file, in any folder, calls `reconfigure(encoding=...)`, `reconfigure(errors=...)` or `reconfigure(**...)` itself.
- Every Python file under `bin/`, and every other tracked Python file with a top-level `__main__` guard, calls the function (`hooks/guard_core.py`'s re-export counts). Test files are outside the scope. A file that runs with no repo beside it (a standalone shim such as `bin/merge`, or a tool a test copies alone) carries `# utf8-home: <reason>` instead. A composite action is fetched whole at its pinned sha, so `hooks/` sits beside it and `actions/` has no exemption.

Why the gap happened: the function began as a private name inside the guard, written for refusal text (2026-09-09). The tools came later and each fixed its own crash on the spot: `bin/mail` wrote, in a comment, "guard_core's helper is private and covers stdout and stderr only". No rule or check said "reuse it", and `bin/red-run` never met the crash until a q_max session ran node's check marks through a cp1252 pipe.

Protected by `lint/check_one_home.py` (run by `lint/test_one_home.py` and the CI step "One-home UTF-8 check"), `hooks/test_utf8_streams.py`, and the cp1252 case in `lint/test_red_run.py`.

## Limits

- Not scanned: a switch through an alias, a stream wrapped by `io.TextIOWrapper`, and test files.
- `merge/`: `say()` has no escape of its own. A name outside cp1252 reaches the pipe as UTF-8, which the tool's readers decode as UTF-8. Its case is `ClaudeMdFlag` in `merge/test_merge.py`.
- Rule 2 checks that the file holds a call. It does not check that the call runs before the first print.

Kind: process
Home: hooks/utf8_streams.py
