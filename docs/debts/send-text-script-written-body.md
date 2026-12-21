# The send reader reads a body a script writes from the old disk copy

**What.** A command that writes a body file and then sends it can leave the reader with the old text on the disk, with no unreadable mark. The writers it does not see: a script (`python3 gen.py && mail send --body-file body.md`), `perl -pi`, `>|`, a redirect after a subshell (`(echo new) > f`, dropped by `_segments` as a segment with no words) and a write inside a `-c` or `eval` string (`bash -c 'printf new > f'`). Owner-facing effect: an unchecked Grant line can pass the relay guard. A script that writes a body and a send of it in one command is normal work, so Claude will hit this. No real send has shown it yet (unmeasured: no replay has looked for this form). Each named writer is a form `_changed_by` (hooks/send_text.py:540) and `_written_by` (hooks/send_text.py:563) do not match.

**Where.** `hooks/send_text.py`, `_send_bodies` (the `written` set, which a nested `-c` call copies and never returns), `_changed_by`, `_written_by`, `STDOUT_REDIRECTS` and `_segments`.

**Decision.** `relayed-grant-read-from-page` (what a relay message carries). The messaging lane's pick: fix the reader, then block what stays unreadable.

**Retire.** `hooks/test_send_text.py` has a case for each writer above that reads as the new text or as unreadable.
