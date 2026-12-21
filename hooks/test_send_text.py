#!/usr/bin/env python3
"""Cases for hooks/send_text.py, the one reader of the message text a call sends.

Run it from the repository root:

    python3 hooks/test_send_text.py

Standard library only, and no test runner. The contract the cases state:
- send_texts(payload) -> list[str]. The payload is a PreToolUse hook payload dict (tool_name, tool_input, cwd).
  The result is the message text(s) the call sends, else [].
- A send tool (SendMessage, mcp__claude-code-remote__send_message, mcp__ccd_session_mgmt__send_message) sends the
  text in its field. The field name comes from hooks/answered_claims.py TEXT_FIELDS and is never copied here.
- A Bash or PowerShell call whose command runs `mail send` sends its body. The forms: `bin/mail send`,
  `python3 bin/mail send`, `mail send`, `mail.cmd send`, a leading VAR=value, and a path to bin/mail. The body is a
  heredoc (<<EOF, <<'EOF', <<"EOF", <<-EOF), a here-string (<<<), a piped echo or printf, or the file of
  `--body-file <path>`. `--body-file -` reads the body from the heredoc or the pipe. A relative path is read against
  the payload's cwd. A read is bounded at 64 KiB. A missing or unreadable file sends nothing and does not raise.
- The body also comes from a file on stdin (`< <path>`, `cat <path> |`), from `--body-file /dev/stdin` with a
  heredoc, and from a PowerShell here-string piped to `mail.cmd send`. `printf` expands its format.
- A wrapper word before the command (`timeout 60 bin/mail send`) does not hide the send. argparse takes `--body <path>`
  and `--body=<path>` as `--body-file`, so both name the body file.
- A `#` inside a word (`--re abc#1`) or inside quotes is no comment. A body line that starts with `#` is body text.
- body_unreadable(payload) -> bool. True for a mail send that names a body file which cannot be read (missing, a
  directory, or written by a command the reader cannot read), and for a body file that an earlier command of the same
  call writes and a later one changes (`sed -i`, `cp` or `mv` onto it, or a `for` loop that rebinds the variable naming
  it). False for a readable file, an empty one included, for `--body-file -`, for a file that an earlier command of the
  same call writes by a heredoc, printf or echo (its text is the body, not the stale copy on disk), for a `>>` append
  to such a file (the appended text starts on its own line), for a command that runs no send, and for a non-mail tool.
  A `-c` flag is a shell string after a shell word or after a wrapper that runs its text (flock, su), and is no shell
  string in `wc -c "$S/file"`. The reader reports it; a guard chooses whether to fail closed.
- Not sends: `mail read`, `take`, `wait`, `status`, and a command that only quotes the words.
- The target of a send, as `addressed_sends` and `mail_sends` give it: the `--to=` form, an argparse prefix (`--t`),
  the last `--to` kept, and two sends in one command each with its own target and body.
- A malformed payload fails open: [] and no exception.

With hooks/send_text.py absent, the cases run against a stub that sends nothing (and body_unreadable a stub that
reports every body readable). Each positive case then fails on its own assert, never on an import error. Each positive
assert sits beside a control in the same case, so a stub that returns [] for everything fails. The fail-open case is
the green control: it passes on the stub by design.

A Bash body is compared after its final newline is removed. A heredoc has no such newline in its text, but echo and
a here-string add one, and the newline is not part of the message.

Temp files live in one run folder from lint/_test_temp.py (test-temp-standard). No case reads the clock.
"""
import contextlib
import importlib.util
import os
import sys
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
from answered_claims import TEXT_FIELDS  # noqa: E402  the send tools and their text fields (the one home)
from shared_names import CREATE_SESSION_TOOL  # noqa: E402  the one home of the create_session tool name
from _transcript import mail_sends  # noqa: E402  the one home of what a mail send counts (lint/_transcript.py)

RUN_FOLDER = _test_temp.run_folder()
FILES = os.path.join(RUN_FOLDER, "files")
os.makedirs(FILES)
MODULE = os.path.join(HERE, "send_text.py")
SEND_TOOLS = tuple(tool for tool in TEXT_FIELDS if tool != CREATE_SESSION_TOOL)
BODY_LIMIT = 64 * 1024
MAIL = "bin/mail send --to cloud/session_b --kind inform"


def write(name, text):
    path = os.path.join(FILES, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return path


BODY_FILE = write("body.md", "from a file\n")
README_FILE = write("README.md", "from the readme\n")
NOTES_FILE = write("notes.md", "notes that name mail send\n")
# Files an earlier segment of a call rewrites: the disk copy holds other text, so a read of it shows as stale.
for name in ("old.md", "cat-out.md", "tee-out.md"):
    write(name, "stale on disk\n")
EMPTY_FILE = write("empty.md", "")
EXACT_FILE = write("exact.md", "y" * BODY_LIMIT)
BIG_FILE = write("big.md", "x" * (BODY_LIMIT + 4096))
os.makedirs(os.path.join(FILES, "subdir"))  # a directory is no readable file


def load_module():
    """hooks/send_text.py as a module, or None while the file is absent."""
    if not os.path.isfile(MODULE):
        return None
    spec = importlib.util.spec_from_file_location("send_text", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


IMPL = load_module()
# With the file absent, stubs: a reader that sends nothing and a body_unreadable that reports every body readable. Each
# positive assert then fails on its own line and not on an import or attribute error.
send_texts = IMPL.send_texts if IMPL else (lambda payload: [])
body_unreadable = getattr(IMPL, "body_unreadable", None) or (lambda payload: False)
addressed_sends = getattr(IMPL, "addressed_sends", None) or (lambda payload: [])


@contextlib.contextmanager
def stdin_at_eof():
    """Points fd 0 at an empty file for one case. A reader that opens /dev/stdin then reads this, never the caller's
    terminal, so a red run cannot hang on it."""
    saved, null = os.dup(0), os.open(os.devnull, os.O_RDONLY)
    try:
        os.dup2(null, 0)
        yield
    finally:
        os.dup2(saved, 0)
        os.close(null)
        os.close(saved)


HANG_CAP = 5  # seconds: a hang guard. A read of a small file ends in milliseconds, so only a blocked read reaches it.


def bounded(fn, *args):
    """("ok", fn(*args)) when the call ends within HANG_CAP seconds, ("raised", exc) when it raises, else ("hung", None).
    The call runs in a daemon thread, so a read blocked on a FIFO stays blocked there and the suite goes on."""
    box = []

    def run():
        try:
            box.append(("ok", fn(*args)))
        except Exception as exc:  # a raise is a result the case names, not a crash of the suite
            box.append(("raised", exc))

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(HANG_CAP)
    return box[0] if box else ("hung", None)


def bash(command, cwd=FILES, tool="Bash"):
    return {"tool_name": tool, "tool_input": {"command": command}, "cwd": cwd}


def send_call(tool, text, cwd=FILES):
    return {"tool_name": tool, "tool_input": {TEXT_FIELDS[tool]: text}, "cwd": cwd}


def heredoc_send(body, op="<<EOF", term="EOF"):
    return bash("%s --body-file - %s\n%s\n%s" % (MAIL, op, body, term))


def bodies(payload):
    """send_texts(payload) with the final newline of each text removed."""
    return [text.rstrip("\n") for text in send_texts(payload)]


MAIL_CMD = "bin/mail send %s --kind inform --body-file body.md"
README_CMD = "bin/mail send --to cloud/session_c --kind inform --body-file README.md"


def addressed(cmd):
    """(to, texts) of each send addressed_sends gives for a Bash command, each text with its final newline removed."""
    return [(to, [text.rstrip("\n") for text in texts]) for to, texts in addressed_sends(bash(cmd))]


def success_lines(*addresses):
    """The bin/mail success line for each address, as a result holds them, one per line."""
    return "".join("sent 0123456789ab to %s\n" % address for address in addresses)


def mail_records(cmd, result):
    """The assistant call and the user result a transcript holds for one Bash call, the result text given."""
    use = {"type": "tool_use", "id": "toolu_send", "name": "Bash", "input": {"command": cmd}}
    return [{"type": "assistant", "cwd": FILES, "message": {"content": [use]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_send",
                                                       "content": result}]}}]


def counted(cmd, result):
    """(addresses, body lines) that mail_sends counts for one Bash call, or None when it counts no send."""
    found = mail_sends(mail_records(cmd, result)).get("toolu_send")
    return None if found is None else (found[0], [line for line in found[1].splitlines() if line])


class SendToolCases(unittest.TestCase):
    def test_each_send_tool_sends_its_text_field_whole(self):
        for tool in SEND_TOOLS:
            with self.subTest(tool=tool):
                self.assertEqual(send_texts(send_call(tool, "first line\nsecond line")), ["first line\nsecond line"],
                                 "a send tool sends its text field, multi-line, whole")

    def test_empty_or_absent_text_sends_nothing(self):
        for tool in SEND_TOOLS:
            with self.subTest(tool=tool):
                self.assertEqual(send_texts(send_call(tool, "hi")), ["hi"], "control: a non-empty text field is sent")
                self.assertEqual(send_texts(send_call(tool, "")), [], "an empty text field sends nothing")
                self.assertEqual(send_texts({"tool_name": tool, "tool_input": {}, "cwd": FILES}), [],
                                 "an absent text field sends nothing")
                self.assertEqual(send_texts(send_call(tool, 5)), [], "a text field that is not a string sends nothing")

    def test_a_tool_that_is_no_send_sends_nothing(self):
        field = TEXT_FIELDS[SEND_TOOLS[0]]
        self.assertEqual(send_texts(send_call(SEND_TOOLS[0], "hi")), ["hi"], "control: a send tool's text is sent")
        for tool in ("Write", "Read", "Edit"):
            with self.subTest(tool=tool):
                self.assertEqual(send_texts({"tool_name": tool, "tool_input": {field: "hi"}, "cwd": FILES}), [],
                                 "a tool that is no send sends nothing, even with the text field")


class BashBodyCases(unittest.TestCase):
    def test_heredoc_forms(self):
        for op, term in (("<<EOF", "EOF"), ("<<'EOF'", "EOF"), ('<<"EOF"', "EOF"), ("<<-EOF", "\tEOF")):
            with self.subTest(op=op):
                self.assertEqual(bodies(heredoc_send("line one\nline two", op, term)), ["line one\nline two"],
                                 "a heredoc body is the text between its operator and its terminator")

    def test_here_string_is_the_body(self):
        self.assertEqual(bodies(bash(MAIL + ' --body-file - <<< "one two"')), ["one two"],
                         "a here-string is the body")

    def test_piped_echo_and_printf_are_the_body(self):
        with self.subTest(form="echo"):
            self.assertEqual(bodies(bash('echo "one two" | ' + MAIL + " --body-file -")), ["one two"],
                             "a piped echo is the body")
        with self.subTest(form="printf"):
            self.assertEqual(bodies(bash("printf 'one two' | " + MAIL + " --body-file -")), ["one two"],
                             "a piped printf is the body")
        with self.subTest(form="printf format"):
            self.assertEqual(bodies(bash("printf '%s\\n' '<relay>' 'second line' | " + MAIL + " --body-file -")),
                             ["<relay>\nsecond line"], "a piped printf expands its format, one line per argument")
        with self.subTest(form="echo through tee"):
            self.assertEqual(bodies(bash("echo hi | tee x | " + MAIL + " --body-file -")), ["hi"],
                             "a piped echo that passes through tee is the body")

    def test_body_file_relative_path_is_read_under_the_payload_cwd(self):
        self.assertEqual(bodies(bash(MAIL + " --body-file body.md", cwd=FILES)), ["from a file"],
                         "a relative --body-file path is read under the payload cwd, not the process cwd")

    def test_body_file_absolute_path_is_read_as_it_is(self):
        path = BODY_FILE.replace("\\", "/")
        self.assertEqual(bodies(bash('%s --body-file "%s"' % (MAIL, path), cwd=RUN_FOLDER)), ["from a file"],
                         "an absolute --body-file path is read whatever the payload cwd")

    def test_body_file_dash_without_a_body_sends_nothing(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a heredoc body under --body-file - is sent")
        self.assertEqual(bodies(bash(MAIL + " --body-file -")), [],
                         "--body-file - with no heredoc and no pipe sends nothing")

    def test_missing_body_file_sends_nothing(self):
        self.assertEqual(bodies(bash(MAIL + " --body-file body.md")), ["from a file"],
                         "control: an existing --body-file is sent")
        self.assertEqual(bodies(bash(MAIL + " --body-file nope.md")), [],
                         "a missing --body-file sends nothing and does not raise")

    def test_unreadable_body_file_sends_nothing(self):
        self.assertEqual(bodies(bash(MAIL + " --body-file body.md")), ["from a file"],
                         "control: a readable --body-file is sent")
        self.assertEqual(bodies(bash(MAIL + " --body-file subdir")), [],
                         "a --body-file that cannot be read as a file sends nothing and does not raise")

    def test_empty_body_file_sends_nothing(self):
        self.assertEqual(bodies(bash(MAIL + " --body-file body.md")), ["from a file"],
                         "control: a non-empty --body-file is sent")
        self.assertEqual(bodies(bash(MAIL + " --body-file " + os.path.basename(EMPTY_FILE))), [],
                         "an empty --body-file sends nothing")

    def test_body_file_read_is_bounded_at_64_kib(self):
        self.assertEqual(bodies(bash(MAIL + " --body-file exact.md")), ["y" * BODY_LIMIT],
                         "control: a file of exactly 64 KiB is read whole")
        self.assertEqual(bodies(bash(MAIL + " --body-file big.md")), ["x" * BODY_LIMIT],
                         "a file over 64 KiB is read to 64 KiB and no further")
        self.assertIs(body_unreadable(bash(MAIL + " --body-file exact.md")), False,
                      "control: a file of exactly 64 KiB is readable")
        self.assertIs(body_unreadable(bash(MAIL + " --body-file big.md")), True,
                      "a file over 64 KiB is unreadable: the reader sends only its first 64 KiB")

    def test_multiple_sends_each_take_their_own_heredoc(self):
        cmd = ("cat <<EOF\nnot a send\nEOF\n" + MAIL + " --body-file - <<EOF\nfirst\nEOF\n"
               + MAIL + " --body-file - <<'EOF'\nsecond\nEOF")
        self.assertEqual(bodies(bash(cmd)), ["first", "second"],
                         "two sends give two bodies, in order; a heredoc on a non-send is no body")

    def test_eof_like_text_inside_a_body_does_not_end_it(self):
        body = "say EOF here\n'EOF'\n\"EOF\"\nEOF.\nEOF2"
        self.assertEqual(bodies(heredoc_send(body, "<<'EOF'", "EOF")), [body],
                         "a line that is not the bare terminator stays in the body")

    def test_a_quoted_string_over_two_lines_is_one_word(self):
        self.assertEqual(bodies(bash('echo "one two" | ' + MAIL + " --body-file -")), ["one two"],
                         "control: a one-line quoted echo is the body")
        cmd = 'echo "first line\nsecond line" | ' + MAIL + " --body-file -"
        self.assertEqual(bodies(bash(cmd)), ["first line\nsecond line"],
                         "a quoted string that runs over two lines is one word, and its echo is the body")

    def test_a_lone_apostrophe_in_a_comment_on_a_send_line_opens_no_quote(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a mail send with a heredoc is sent")
        cmd = MAIL + " --body-file - <<EOF  # don't stop\nbody line\nEOF"
        self.assertEqual(bodies(bash(cmd)), ["body line"],
                         "a lone apostrophe in a comment on the send line opens no quote, so the heredoc is read")

    def test_a_heredoc_body_line_ending_in_a_backslash_keeps_the_terminator(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a heredoc body under --body-file - is sent")
        cmd = MAIL + " --body-file - <<'EOF'\ndir is C:\\\nEOF\n" + MAIL + " --body-file README.md"
        self.assertEqual(bodies(bash(cmd)), ["dir is C:\\", "from the readme"],
                         "a quoted heredoc line ending in a backslash is literal: the terminator still ends the body, "
                         "and the later --body-file send is read")

    def test_a_comment_ending_in_a_backslash_joins_no_line(self):
        self.assertEqual(bodies(bash(MAIL + " --body-file body.md")), ["from a file"],
                         "control: a send line with no comment before it is read")
        cmd = "# copy to C:\\temp\\\n" + MAIL + " --body-file body.md"
        self.assertEqual(bodies(bash(cmd)), ["from a file"],
                         "a comment that ends in a backslash does not join the line after it, so the send is read")

    def test_eof_inside_quotes_in_a_here_string_is_the_body(self):
        self.assertEqual(bodies(bash(MAIL + ' --body-file - <<< "EOF"')), ["EOF"],
                         "a here-string whose quoted text is the word EOF is the body")

    def test_each_command_form_of_mail_send_sends_its_body(self):
        send = " --to cloud/session_b --kind inform --body-file - <<EOF\nform body\nEOF"
        forms = (  # (form, command, the text it sends)
            ("bin/mail send", "bin/mail send" + send, "form body"),
            ("python3 bin/mail send", "python3 bin/mail send" + send, "form body"),
            ("mail send", "mail send" + send, "form body"),
            ("mail.cmd send", "mail.cmd send" + send, "form body"),
            ("MAILBOX_REPO=/x/repo bin/mail send", "MAILBOX_REPO=/x/repo bin/mail send" + send, "form body"),
            ("/x/repo/bin/mail send", "/x/repo/bin/mail send" + send, "form body"),
            ("timeout 60 bin/mail send", "timeout 60 bin/mail send" + send, "form body"),
            ("env FOO=1", "env FOO=1 bin/mail send" + send, "form body"),
            ("nice", "nice bin/mail send" + send, "form body"),
            ("nohup", "nohup bin/mail send" + send, "form body"),
            ("command", "command bin/mail send" + send, "form body"),
            ("exec", "exec bin/mail send" + send, "form body"),
            ("time", "time bin/mail send" + send, "form body"),
            ("for loop", "for x in a; do bin/mail send" + send + "\ndone", "form body"),
            ("if", "if true; then bin/mail send" + send + "\nfi", "form body"),
            ("brace group", "{ bin/mail send" + send + "\n}", "form body"),
            ("bash -c", "bash -c 'bin/mail send --to cloud/session_b --kind inform --body-file body.md'",
             "from a file"),
            ("eval", 'eval "bin/mail send --to cloud/session_b --kind inform --body-file -" <<EOF\nform body\nEOF',
             "form body"),
            # A wrapper that runs its -c text as a shell command (flock, su, timeout, nohup) reads that text as a shell
            # string, as bash -c does, whatever word the wrapper takes before -c.
            ("flock -c", "flock lock.md -c \"echo 'one two' | mail send --to cloud/session_b --kind inform --body-file -\"",
             "one two"),
            ("flock -w N -c", "flock -w 5 lock.md -c \"echo 'one two' | mail send --to cloud/session_b --kind inform --body-file -\"",
             "one two"),
            ("su -c", "su -c \"echo 'one two' | mail send --to cloud/session_b --kind inform --body-file -\"", "one two"),
            ("su USER -c", "su root -c \"echo 'one two' | mail send --to cloud/session_b --kind inform --body-file -\"",
             "one two"),
            ("timeout 5 bash -c", "timeout 5 bash -c 'bin/mail send --to cloud/session_b --kind inform --body-file body.md'",
             "from a file"),
            ("nohup sh -c", "nohup sh -c 'bin/mail send --to cloud/session_b --kind inform --body-file body.md'",
             "from a file"),
            # A wrapper outside SHELL_WORDS (script, sg) hands its -c text to a shell too, so the text is read as one.
            ("script -qc", "script -qc \"echo 'one two' | mail send --to cloud/session_b --kind inform --body-file -\" /dev/null",
             "one two"),
            ("sg -c", "sg staff -c \"echo 'one two' | mail send --to cloud/session_b --kind inform --body-file -\"", "one two"),
        )
        for form, cmd, text in forms:
            with self.subTest(form=form):
                self.assertEqual(bodies(bash(cmd)), [text], "a mail send in this form sends its body")

    def test_python_interpreter_keeps_the_body_file_flag(self):
        # The interpreter's own flag (-u) is dropped, but --body-file after `send` is an argument of the mail script.
        # Dropping every dashed word after python3 loses it, and the file's text is then never sent.
        self.assertEqual(bodies(bash("python3 bin/mail send --to x --kind y --body-file body.md")), ["from a file"],
                         "python3 bin/mail send reads its --body-file under the payload cwd")
        self.assertEqual(bodies(bash("python3 -u bin/mail send --to x --kind y --body-file body.md")), ["from a file"],
                         "python3 -u bin/mail send drops only the interpreter flag, and reads its --body-file")
        for form in ("python3 -X dev bin/mail send", "py -3 bin/mail send"):
            with self.subTest(form=form):
                self.assertEqual(bodies(bash(form + " --to x --kind y --body-file body.md")), ["from a file"],
                                 "an interpreter option with a value is dropped with its value, and --body-file "
                                 "is read")

    def test_powershell_call_sends_its_body(self):
        with self.subTest(form="piped body"):
            self.assertEqual(bodies(bash('echo "one two" | mail.cmd send --to cloud/session_b --kind inform --body-file -',
                                         tool="PowerShell")), ["one two"],
                             "a PowerShell call sends its piped body")
        with self.subTest(form="body file"):
            self.assertEqual(bodies(bash("bin\\mail.cmd send --to cloud/session_b --kind inform --body-file body.md",
                                         tool="PowerShell")), ["from a file"],
                             "a PowerShell mail.cmd send reads its --body-file under the payload cwd")
        with self.subTest(form="here-string"):
            self.assertEqual(bodies(bash("@'\nline one\nline two\n'@ | mail.cmd send --to cloud/session_b --kind inform"
                                         " --body-file -", tool="PowerShell")), ["line one\nline two"],
                             "a PowerShell here-string piped to mail.cmd send is the body")
        with self.subTest(form="quoted text piped"):
            self.assertEqual(bodies(bash('"text" | bin\\mail.cmd send --to cloud/session_b --kind inform --body-file -',
                                         tool="PowerShell")), ["text"],
                             "a PowerShell string piped to mail.cmd send is the body")
        with self.subTest(form="Write-Output piped"):
            self.assertEqual(bodies(bash("Write-Output 'text' | bin\\mail.cmd send --to cloud/session_b --kind inform"
                                         " --body-file -", tool="PowerShell")), ["text"],
                             "a PowerShell Write-Output piped to mail.cmd send is the body")

    def test_a_body_read_from_a_file_on_stdin_is_the_body(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a heredoc body under --body-file - is sent")
        with self.subTest(form="stdin redirect"):
            self.assertEqual(bodies(bash(MAIL + " --body-file - < body.md")), ["from a file"],
                             "a stdin redirect from a file is the body, read under the payload cwd")
        with self.subTest(form="piped cat"):
            self.assertEqual(bodies(bash("cat body.md | " + MAIL + " --body-file -")), ["from a file"],
                             "a piped cat of a file is the body, read under the payload cwd")
        with self.subTest(form="PowerShell Get-Content"):
            self.assertEqual(bodies(bash("Get-Content body.md | bin\\mail.cmd send --to cloud/session_b --kind inform"
                                         " --body-file -", tool="PowerShell")), ["from a file"],
                             "a Get-Content file piped to mail.cmd send is the body, read under the payload cwd")
        with self.subTest(form="stdin redirect on the outer shell -c"):
            cmd = "sh -c 'bin/mail send --to cloud/session_b --kind inform --body-file -' < body.md"
            self.assertEqual(bodies(bash(cmd)), ["from a file"],
                             "a file redirected into a shell -c that runs the send is the body")
        with self.subTest(form="piped cat into the outer bash -c"):
            self.assertEqual(bodies(bash("cat body.md | bash -c 'bin/mail send --to cloud/session_b --kind inform"
                                         " --body-file -'")), ["from a file"],
                             "a file piped into a bash -c that runs the send is the body")

    def test_body_file_dev_stdin_takes_the_heredoc(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a heredoc body under --body-file - is sent")
        with stdin_at_eof():
            self.assertEqual(bodies(bash(MAIL + " --body-file /dev/stdin <<'EOF'\nline one\nEOF")), ["line one"],
                             "--body-file /dev/stdin takes the heredoc, as --body-file - does")

    def test_body_file_abbreviation_and_equals_spelling_are_read(self):
        self.assertEqual(bodies(bash(MAIL + " --body-file=body.md")), ["from a file"],
                         "control: --body-file=<path> is read")
        with self.subTest(form="--body <path>"):
            self.assertEqual(bodies(bash(MAIL + " --body body.md")), ["from a file"],
                             "argparse takes --body as the prefix of --body-file, so its path is read")
        with self.subTest(form="--body=<path>"):
            self.assertEqual(bodies(bash(MAIL + " --body=body.md")), ["from a file"],
                             "argparse takes --body=<path> as --body-file, so its path is read")

    def test_a_hash_inside_a_word_or_quotes_is_no_comment(self):
        self.assertEqual(bodies(heredoc_send("body line")), ["body line"], "control: a heredoc body is sent")
        with self.subTest(form="hash inside a word"):
            self.assertEqual(bodies(bash(MAIL + " --re abc#1 --body-file - <<'EOF'\nbody line\nEOF")), ["body line"],
                             "an unquoted # inside a word is no comment, so the heredoc after it is read")
        with self.subTest(form="hash inside quotes"):
            cmd = MAIL + ' --re "abc#1" --body-file - <<\'EOF\'\nbody line\nEOF'
            self.assertEqual(bodies(bash(cmd)), ["body line"],
                             "a # inside quotes is no comment, so the heredoc after it is read")
        with self.subTest(form="body lines that start with hash"):
            self.assertEqual(bodies(heredoc_send("# heading\n# second line")), ["# heading\n# second line"],
                             "a body line that starts with # is body text")

    def test_an_empty_quoted_argument_keeps_the_body(self):
        # shlex reads `''` as an empty word. A reader that takes it for a command separator loses the send's body.
        with self.subTest(form="control: a non-empty --subject before a heredoc"):
            cmd = MAIL + " --subject x --body-file - <<EOF\nform body\nEOF"
            self.assertEqual(bodies(bash(cmd)), ["form body"],
                             "control: a --subject with a value before a heredoc body is sent")
        with self.subTest(form="an empty --subject before a heredoc"):
            cmd = MAIL + " --subject '' --body-file - <<EOF\nform body\nEOF"
            self.assertEqual(bodies(bash(cmd)), ["form body"],
                             "an empty quoted --subject before a heredoc body does not drop the heredoc body")
        with self.subTest(form="control: a non-empty --subject before a body file"):
            self.assertEqual(bodies(bash(MAIL + " --subject x --body-file body.md")), ["from a file"],
                             "control: a --subject with a value before a --body-file is sent")
        with self.subTest(form="an empty --subject before a body file"):
            self.assertEqual(bodies(bash(MAIL + " --subject '' --body-file body.md")), ["from a file"],
                             "an empty quoted --subject before a --body-file does not drop the file's body")


class NonSendCases(unittest.TestCase):
    def test_commands_that_run_no_mail_send_send_nothing(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a mail send with a heredoc is sent")
        for cmd in ("ls -la", "git status", "echo hello", "cat <<EOF\nnot a send\nEOF"):
            with self.subTest(cmd=cmd):
                self.assertEqual(bodies(bash(cmd)), [], "a command that runs no mail send sends nothing")

    def test_a_command_that_only_quotes_the_words_sends_nothing(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a mail send with a heredoc is sent")
        for cmd in ('echo "mail send"', "grep 'mail send' notes.md", "git commit -m 'mail send'",
                    'echo "bin/mail send --to cloud/session_b --kind inform --body-file - <<EOF"', 'echo "x <<EOF"',
                    "echo mail send --body-file body.md", 'echo "mail send --body-file body.md"',
                    'cat notes.md | grep -c "mail send"', "git log --oneline | grep -c 'mail send'",
                    "grep -c 'mail send' < notes.md"):
            with self.subTest(cmd=cmd):
                self.assertEqual(bodies(bash(cmd)), [], "a command that only quotes mail send is no send")
                self.assertIs(body_unreadable(bash(cmd)), False,
                              "a command that only quotes mail send has no body it cannot read")

    def test_mail_subcommands_other_than_send_send_nothing(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a mail send with a heredoc is sent")
        for cmd in ("bin/mail read", "bin/mail read --addr cloud/session_a", "bin/mail take abc",
                    "bin/mail wait", "bin/mail status"):
            with self.subTest(cmd=cmd):
                self.assertEqual(bodies(bash(cmd)), [], "a mail subcommand other than send is no send")


class BodyUnreadableCases(unittest.TestCase):
    """body_unreadable(payload) -> bool. The reader only reports the state; a guard chooses whether to fail closed."""

    def test_a_named_body_file_that_cannot_be_read_is_unreadable(self):
        absent = os.path.join(FILES, "nope.md").replace("\\", "/")
        ps_send = "bin\\mail.cmd send --to cloud/session_b --kind inform --body-file nope.md"
        # each of these writes its file in an earlier command the reader cannot read; the stale files on disk hold other
        # text, so a reader that opens the disk copy sends the stale text instead of nothing
        cases = (
            ("missing relative path", bash(MAIL + " --body-file nope.md")),
            ("written earlier by a script the reader cannot read, over a stale file",
             bash("python3 make_body.py > old.md && " + MAIL + " --body-file old.md")),
            ("written earlier by a brace group that copies another file with sed",
             bash("{ echo head; sed -n 1p body.md; } > old.md && " + MAIL + " --body-file old.md")),
            ("written earlier by a brace group that copies another file with tail",
             bash("{ echo head; tail -n 1 body.md; } > old.md && " + MAIL + " --body-file old.md")),
            ("written earlier by tee over a stale file",
             bash("printf new | tee tee-out.md\n" + MAIL + " --body-file tee-out.md")),
            ("a directory", bash(MAIL + " --body-file subdir")),
            ("missing absolute path", bash('%s --body-file "%s"' % (MAIL, absent))),
            ("--body-file=<path>", bash(MAIL + " --body-file=nope.md")),
            ("python3 bin/mail send", bash("python3 bin/mail send --to x --kind y --body-file nope.md")),
            ("PowerShell mail.cmd send", bash(ps_send, tool="PowerShell")),
            # A later command changes the file the earlier one wrote. Each named source or loop value is absent from the
            # fixture, so unreadable is the only right answer, whatever the reader does with the disk.
            ("written earlier, then rewritten in place by sed -i",
             bash("printf new > sed-out.md && sed -i 's/new/other/' sed-out.md && " + MAIL + " --body-file sed-out.md")),
            # BSD sed takes `-i ''`: the empty word is an operand of the command, not the end of its segment.
            ("written earlier, then rewritten in place by BSD sed -i ''",
             bash("printf new > sed-out.md && sed -i '' 's/new/other/' sed-out.md && "
                  + MAIL + " --body-file sed-out.md")),
            ("written earlier through a VAR=literal path, then rewritten in place by BSD sed -i ''",
             bash('f=sed-out.md; printf new > "$f" && sed -i \'\' \'s/new/other/\' "$f" && '
                  + MAIL + ' --body-file "$f"')),
            ("written earlier, then overwritten by cp from a file the call never makes",
             bash("printf new > cp-out.md && cp nope-src.md cp-out.md && " + MAIL + " --body-file cp-out.md")),
            ("written earlier, then replaced by mv from a file the call never makes",
             bash("printf new > mv-out.md && mv nope-src.md mv-out.md && " + MAIL + " --body-file mv-out.md")),
            ("written earlier, then a for loop rebinds the variable that names it",
             bash('f=loop-out.md; printf new > "$f" && for f in nope.md; do :; done && ' + MAIL + ' --body-file "$f"')),
        )
        with self.subTest(form="control: a body file that no earlier segment writes is read"):
            cmd = "printf new > other.md && " + MAIL + " --body-file body.md"
            self.assertEqual(bodies(bash(cmd)), ["from a file"],
                             "control: a body file that no earlier segment writes is read")
        for form, payload in cases:
            with self.subTest(form=form):
                self.assertEqual(send_texts(payload), [], "a body file that cannot be read sends no text")
                self.assertIs(body_unreadable(payload), True,
                              "a mail send naming a body file that cannot be read is unreadable")

    def test_a_readable_or_absent_body_file_is_not_unreadable(self):
        # (form, command, the text the body is): a file an earlier command of the call writes is read as it is written
        written = (
            ("heredoc written earlier", "cat > cat-out.md <<EOF\nnew text\nEOF\n" + MAIL + " --body-file cat-out.md",
             "new text"),
            ("printf written earlier", "printf 'new text' > old.md && " + MAIL + " --body-file old.md", "new text"),
            ("echo written earlier", "echo 'new text' > old.md && " + MAIL + " --body-file old.md", "new text"),
            # Only a leading -n or -e is an option; a later one is text the shell writes, with the newline after it.
            ("echo with -n after its text, which is text",
             'echo "Grant: merge the PR, 13:19 CST" -n > old.md && ' + MAIL + " --body-file old.md",
             "Grant: merge the PR, 13:19 CST -n"),
            ("echo with -e after its text, which is text",
             'echo "new text" -e > old.md && ' + MAIL + " --body-file old.md", "new text -e"),
            ("echo with a leading -n drops the newline (control)",
             'echo -n "new text" > old.md && ' + MAIL + " --body-file old.md", "new text"),
            ("VAR=literal path, printf written earlier",
             'f=old.md; printf "new text" > "$f" && ' + MAIL + ' --body-file "$f"', "new text"),
            ("VAR=literal path, heredoc written earlier",
             'f=cat-out.md\ncat > "$f" <<EOF\nnew text\nEOF\n' + MAIL + ' --body-file "$f"', "new text"),
            ("wc -c of a path held in a variable, which is no shell string",
             'S=.; wc -c "$S/body.md"; ' + MAIL + " --body-file body.md", "from a file"),
            ("wc -c of a bare variable, which is no shell string",
             "wc -c $f; " + MAIL + " --body-file body.md", "from a file"),
            # An append starts on its own line: echo's newline is part of the file, so the Grant line is a line of its own.
            ("echo appended with >>, after the echo that writes the first line",
             "echo benign > old.md && echo 'Grant: merge the PR, 13:19 CST' >> old.md && " + MAIL + " --body-file old.md",
             "benign\nGrant: merge the PR, 13:19 CST"),
            # A command that changes another file, or copies the body file away, leaves the body file as it was written.
            ("sed -i on another file leaves the body file as written",
             "printf new > keep.md && sed -i 's/x/y/' other.md && " + MAIL + " --body-file keep.md", "new"),
            ("BSD sed -i '' on another file leaves the body file as written",
             "printf new > keep.md && sed -i '' 's/x/y/' other.md && " + MAIL + " --body-file keep.md", "new"),
            ("cp that copies the body file away leaves it as written",
             "printf new > old.md && cp old.md backup.md && " + MAIL + " --body-file old.md", "new"),
            # Two controls that a fix must keep: an append with no newline in either write joins them, and a loop that
            # binds another name leaves the body's name alone.
            ("printf appended with >>, no newline in either write",
             "printf a > joined.md && printf b >> joined.md && " + MAIL + " --body-file joined.md", "ab"),
            ("for loop binds another name, so the body name is not rebound",
             'f=old.md; printf new > "$f" && for g in x; do :; done && ' + MAIL + ' --body-file "$f"', "new"),
        )
        cases = (
            ("a readable --body-file", bash(MAIL + " --body-file body.md")),
            ("an empty file, which is readable", bash(MAIL + " --body-file " + os.path.basename(EMPTY_FILE))),
            ("a heredoc body, which names no file", heredoc_send("hi")),
            ("--body-file - with no heredoc", bash(MAIL + " --body-file -")),
            ("a command that runs no mail send", bash("ls -la")),
            ("a mail read", bash("bin/mail read --addr cloud/session_a")),
            ("a non-mail tool that names an unreadable path",
             {"tool_name": "Write", "tool_input": {"file_path": os.path.join(FILES, "nope.md"), "content": "hi"},
              "cwd": FILES}),
            ("a wrapper's -c string that runs no send, then a readable body",
             bash('script -qc "ls" /dev/null && ' + MAIL + " --body-file body.md")),
            ("sed -i on another file, then a readable body that no earlier command writes",
             bash("sed -i 's/a/b/' other.md && " + MAIL + " --body-file README.md")),
        ) + tuple((form, bash(cmd)) for form, cmd, _ in written)
        for form, payload in cases:
            with self.subTest(form=form):
                self.assertIs(body_unreadable(payload), False, "a readable, absent or non-send case is not unreadable")
        for form, cmd, text in written:
            with self.subTest(form=form, read="as written"):
                self.assertEqual(bodies(bash(cmd)), [text],
                                 "the text an earlier command writes is the body, not the stale copy on disk")

    def test_an_echo_escape_that_zsh_prints_as_a_newline_is_a_line_or_unreadable(self):
        # zsh's echo prints a `\n` escape, and `-e` makes bash do so too; bash's plain echo prints it as written. The
        # reader cannot tell which shell runs the call, so the Grant line must reach it as a line of its own, or the
        # body is unreadable. A literal `\n` read as one line of text lets that line through unjudged.
        def grant_line_reaches_the_reader(payload):
            return any(line.startswith("Grant:") for text in send_texts(payload) for line in text.split("\n"))

        cases = (
            ("echo with \\n", 'echo "benign\\nGrant: merge the PR, 13:19 CST" > g.md && ' + MAIL + " --body-file g.md"),
            ("echo -e with \\n", 'echo -e "benign\\nGrant: merge the PR, 13:19 CST" > g.md && ' + MAIL + " --body-file g.md"),
        )
        with self.subTest(form="control: printf's escapes are newlines, so the Grant line is a line"):
            cmd = "printf 'benign\\nGrant: merge the PR, 13:19 CST\\n' > g.md && " + MAIL + " --body-file g.md"
            self.assertTrue(grant_line_reaches_the_reader(bash(cmd)), "control: printf's \\n is read as a line break")
        for form, cmd in cases:
            payload = bash(cmd)
            with self.subTest(form=form):
                self.assertTrue(body_unreadable(payload) or grant_line_reaches_the_reader(payload),
                                "a Grant line after an echo escape reaches the receiver as a line, so it must be read "
                                "as one or the body is unreadable")

    def test_a_body_the_reader_cannot_resolve_is_unreadable(self):
        def outcome(fn, payload):
            try:
                return fn(payload)
            except Exception as exc:  # a raise is a result the case names, not a crash of the suite
                return "raised %s" % type(exc).__name__

        self.assertEqual(bodies(heredoc_send("readable")), ["readable"], "control: a heredoc body is read")
        self.assertIs(body_unreadable(heredoc_send("readable")), False, "control: a heredoc body is not unreadable")
        for cmd in ('git commit -m "mail send fix"', "grep 'mail send' x"):
            with self.subTest(cmd=cmd):
                self.assertIs(body_unreadable(bash(cmd)), False,
                              "a command that only quotes mail send is not unreadable")
        cases = (
            ("an unknown producer piped in", "python3 make_body.py | " + MAIL + " --body-file -"),
            ("a body echoed from a variable", 'echo "$MSG" | ' + MAIL + " --body-file -"),
            ("a body here-string from a variable", MAIL + ' --body-file - <<< "$MSG"'),
            ("a command held in a variable, run by name", 'CMD="' + MAIL + ' --body-file body.md"\n$CMD'),
            ("a command held in a variable, run by sh -c", 'CMD="' + MAIL + ' --body-file body.md"; sh -c "$CMD"'),
            ("a command name held in a variable",
             "m=bin/mail; $m send --to cloud/session_b --kind inform --body-file body.md"),
            ("a quote that never closes", "echo $'it\\'s' | " + MAIL + " --body-file -"),
            # A change to a file the reader cannot name (a loop variable, a printf -v, a += value) may rewrite the body
            # file, so the disk copy of a literal body file is no answer either.
            ("a body path that += rebinds, which the reader cannot follow",
             'f=README.md; f+=.bak; ' + MAIL + ' --body-file "$f"'),
            ("a for loop's sed -i changes the literal body file through its loop variable",
             "for f in README.md; do sed -i 's/a/b/' \"$f\"; done && " + MAIL + " --body-file README.md"),
            ("a for loop's sed -i changes the literal body file through the loop variable F",
             "for F in README.md; do sed -i 's/a/b/' \"$F\"; done && " + MAIL + " --body-file README.md"),
            ("a printf -v name that sed -i changes, then a literal body file",
             "printf -v f '%s' README.md && sed -i 's/a/b/' \"$f\" && " + MAIL + " --body-file README.md"),
        )
        for form, command in cases:
            with self.subTest(form=form):
                payload = bash(command)
                self.assertIs(outcome(body_unreadable, payload), True,
                              "a mail send whose body the reader cannot resolve is unreadable")
                self.assertEqual(outcome(send_texts, payload), [], "a body the reader cannot resolve gives no text")


@unittest.skipIf(os.name == "nt", "a FIFO is a POSIX file; Windows has no os.mkfifo")
class FifoBodyCases(unittest.TestCase):
    def test_a_fifo_body_file_with_no_writer_ends_the_read(self):
        os.mkfifo(os.path.join(FILES, "no-writer.fifo"))
        payload = bash(MAIL + " --body-file no-writer.fifo")
        self.assertEqual(bodies(bash(MAIL + " --body-file body.md")), ["from a file"],
                         "control: a readable --body-file is sent")
        with self.subTest(call="send_texts"):
            self.assertEqual(bounded(send_texts, payload), ("ok", []),
                             "a --body-file FIFO with no writer ends the read and sends nothing")
        with self.subTest(call="body_unreadable"):
            self.assertEqual(bounded(body_unreadable, payload), ("ok", True),
                             "a --body-file FIFO with no writer ends the read and is unreadable")


class AddressedSendsCases(unittest.TestCase):
    """The `--to` each send names, as addressed_sends gives it. Each pin sits beside a control with one plain `--to`."""

    def test_equals_form_names_the_same_address(self):
        self.assertEqual(addressed(MAIL_CMD % "--to cloud/session_b"), [("cloud/session_b", ["from a file"])],
                         "control: a spaced --to names its address")
        self.assertEqual(addressed(MAIL_CMD % "--to=cloud/session_b"), [("cloud/session_b", ["from a file"])],
                         "--to=<address> names the same address")

    def test_argparse_prefix_of_to_names_the_same_address(self):
        self.assertEqual(addressed(MAIL_CMD % "--to cloud/session_b"), [("cloud/session_b", ["from a file"])],
                         "control: a spaced --to names its address")
        self.assertEqual(addressed(MAIL_CMD % "--t cloud/session_b"), [("cloud/session_b", ["from a file"])],
                         "the prefix --t names the same address, as argparse reads it")

    def test_the_last_to_wins(self):
        self.assertEqual(addressed(MAIL_CMD % "--to cloud/session_c"), [("cloud/session_c", ["from a file"])],
                         "control: one --to names its address")
        self.assertEqual(addressed(MAIL_CMD % "--to cloud/session_b --to cloud/session_c"),
                         [("cloud/session_c", ["from a file"])], "two --to flags: the last one is the address")

    def test_two_sends_keep_their_own_targets(self):
        one = MAIL_CMD % "--to cloud/session_b"
        self.assertEqual(addressed(one), [("cloud/session_b", ["from a file"])], "control: one send, one target")
        self.assertEqual(addressed(one + " && " + README_CMD),
                         [("cloud/session_b", ["from a file"]), ("cloud/session_c", ["from the readme"])],
                         "each send keeps its own --to and its own body")


class MailSentsCases(unittest.TestCase):
    """The sends _transcript.mail_sends counts: a send counts under the address its own `--to` names, and only when
    the result holds the success line for that address. Each pin sits beside a control."""

    def test_equals_form_counts_its_address(self):
        line = success_lines("cloud/session_b")
        self.assertEqual(counted(MAIL_CMD % "--to cloud/session_b", line), ({"cloud/session_b"}, ["from a file"]),
                         "control: a spaced --to counts when the result holds its line")
        self.assertEqual(counted(MAIL_CMD % "--to=cloud/session_b", line), ({"cloud/session_b"}, ["from a file"]),
                         "--to=<address> counts when the result holds the line for that address")

    def test_argparse_prefix_of_to_counts_its_address(self):
        line = success_lines("cloud/session_b")
        self.assertEqual(counted(MAIL_CMD % "--to cloud/session_b", line), ({"cloud/session_b"}, ["from a file"]),
                         "control: a spaced --to counts when the result holds its line")
        self.assertEqual(counted(MAIL_CMD % "--t cloud/session_b", line), ({"cloud/session_b"}, ["from a file"]),
                         "the prefix --t counts under the address it names")

    def test_the_last_to_wins_for_the_counted_address(self):
        line = success_lines("cloud/session_c")
        self.assertEqual(counted(MAIL_CMD % "--to cloud/session_c", line), ({"cloud/session_c"}, ["from a file"]),
                         "control: one --to counts under its address")
        self.assertEqual(counted(MAIL_CMD % "--to cloud/session_b --to cloud/session_c", line),
                         ({"cloud/session_c"}, ["from a file"]),
                         "two --to flags: the line must name the last address, which is the one counted")

    def test_two_sends_count_their_own_targets_and_bodies(self):
        one = MAIL_CMD % "--to cloud/session_b"
        both = one + " && " + README_CMD
        self.assertEqual(counted(one, success_lines("cloud/session_b")), ({"cloud/session_b"}, ["from a file"]),
                         "control: one send that landed counts under its address")
        self.assertEqual(counted(both, success_lines("cloud/session_b", "cloud/session_c")),
                         ({"cloud/session_b", "cloud/session_c"}, ["from a file", "from the readme"]),
                         "both sends landed: each counts under its own address, with its own body")
        self.assertEqual(counted(both, success_lines("cloud/session_b")), ({"cloud/session_b"}, ["from a file"]),
                         "only the first send landed: the second body does not count under the first address")


class FailOpenControl(unittest.TestCase):
    """A malformed payload sends nothing and does not raise. A stub passes it by design. A raise is a failure that
    names the exception, so the reader's raise is an assert, never a crash of the suite."""

    def test_malformed_payload_sends_nothing(self):
        payloads = [None, "text", [], {}, {"tool_name": "Bash"}, {"tool_name": "Bash", "tool_input": None},
                    {"tool_name": "Bash", "tool_input": {"command": 5}},
                    {"tool_name": SEND_TOOLS[0], "tool_input": "hi"},
                    {"tool_name": "Bash", "tool_input": {"command": MAIL + " --body-file body.md"}},
                    {"tool_name": ["Bash"], "tool_input": {"command": MAIL + " --body-file body.md"}},
                    {"tool_name": {"name": "Bash"}, "tool_input": {"command": MAIL + " --body-file body.md"}}]
        for payload in payloads:
            with self.subTest(payload=repr(payload)[:60]):
                try:
                    texts = send_texts(payload)
                except Exception as exc:
                    self.fail("a malformed payload raised %s, not []" % type(exc).__name__)
                self.assertEqual(texts, [], "a malformed payload fails open: no text, no raise")


if __name__ == "__main__":
    unittest.main()
