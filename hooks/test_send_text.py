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
- Not sends: `mail read`, `take`, `wait`, `status`, and a command that only quotes the words.
- A malformed payload fails open: [] and no exception.

With hooks/send_text.py absent, the cases run against a stub that sends nothing. Each positive case then fails on
its own assert, never on an import error. Each positive assert sits beside a control in the same case, so a stub
that returns [] for everything fails. The fail-open case is the green control: it passes on the stub by design.

A Bash body is compared after its final newline is removed. A heredoc has no such newline in its text, but echo and
a here-string add one, and the newline is not part of the message.

Temp files live in one run folder from lint/_test_temp.py (test-temp-standard). No case reads the clock.
"""
import importlib.util
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
from answered_claims import TEXT_FIELDS  # noqa: E402  the send tools and their text fields (the one home)

RUN_FOLDER = _test_temp.run_folder()
FILES = os.path.join(RUN_FOLDER, "files")
os.makedirs(FILES)
MODULE = os.path.join(HERE, "send_text.py")
SEND_TOOLS = tuple(tool for tool in TEXT_FIELDS if not tool.endswith("__create_session"))
BODY_LIMIT = 64 * 1024
MAIL = "bin/mail send --to cloud/session_b --kind inform"


def write(name, text):
    path = os.path.join(FILES, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return path


BODY_FILE = write("body.md", "from a file\n")
EMPTY_FILE = write("empty.md", "")
EXACT_FILE = write("exact.md", "y" * BODY_LIMIT)
BIG_FILE = write("big.md", "x" * (BODY_LIMIT + 4096))
os.makedirs(os.path.join(FILES, "subdir"))  # a directory is no readable file


def load_send_texts():
    """hooks/send_text.py's send_texts. With the file absent, a stub that sends nothing, so each positive case
    fails on its own assert and not on an import error."""
    if not os.path.isfile(MODULE):
        return lambda payload: []
    spec = importlib.util.spec_from_file_location("send_text", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.send_texts


send_texts = load_send_texts()


def bash(command, cwd=FILES, tool="Bash"):
    return {"tool_name": tool, "tool_input": {"command": command}, "cwd": cwd}


def send_call(tool, text, cwd=FILES):
    return {"tool_name": tool, "tool_input": {TEXT_FIELDS[tool]: text}, "cwd": cwd}


def heredoc_send(body, op="<<EOF", term="EOF"):
    return bash("%s --body-file - %s\n%s\n%s" % (MAIL, op, body, term))


def bodies(payload):
    """send_texts(payload) with the final newline of each text removed."""
    return [text.rstrip("\n") for text in send_texts(payload)]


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

    def test_multiple_sends_each_take_their_own_heredoc(self):
        cmd = ("cat <<EOF\nnot a send\nEOF\n" + MAIL + " --body-file - <<EOF\nfirst\nEOF\n"
               + MAIL + " --body-file - <<'EOF'\nsecond\nEOF")
        self.assertEqual(bodies(bash(cmd)), ["first", "second"],
                         "two sends give two bodies, in order; a heredoc on a non-send is no body")

    def test_eof_like_text_inside_a_body_does_not_end_it(self):
        body = "say EOF here\n'EOF'\n\"EOF\"\nEOF.\nEOF2"
        self.assertEqual(bodies(heredoc_send(body, "<<'EOF'", "EOF")), [body],
                         "a line that is not the bare terminator stays in the body")

    def test_eof_inside_quotes_in_a_here_string_is_the_body(self):
        self.assertEqual(bodies(bash(MAIL + ' --body-file - <<< "EOF"')), ["EOF"],
                         "a here-string whose quoted text is the word EOF is the body")

    def test_each_command_form_of_mail_send_sends_its_body(self):
        forms = ("bin/mail send", "python3 bin/mail send", "mail send", "mail.cmd send",
                 "MAILBOX_REPO=/x/repo bin/mail send", "/x/repo/bin/mail send")
        for form in forms:
            with self.subTest(form=form):
                cmd = form + " --to cloud/session_b --kind inform --body-file - <<EOF\nform body\nEOF"
                self.assertEqual(bodies(bash(cmd)), ["form body"], "a mail send in this form sends its body")

    def test_python_interpreter_keeps_the_body_file_flag(self):
        # The interpreter's own flag (-u) is dropped, but --body-file after `send` is an argument of the mail script.
        # Dropping every dashed word after python3 loses it, and the file's text is then never sent.
        self.assertEqual(bodies(bash("python3 bin/mail send --to x --kind y --body-file body.md")), ["from a file"],
                         "python3 bin/mail send reads its --body-file under the payload cwd")
        self.assertEqual(bodies(bash("python3 -u bin/mail send --to x --kind y --body-file body.md")), ["from a file"],
                         "python3 -u bin/mail send drops only the interpreter flag, and reads its --body-file")

    def test_powershell_call_sends_its_body(self):
        with self.subTest(form="piped body"):
            self.assertEqual(bodies(bash('echo "one two" | mail.cmd send --to cloud/session_b --kind inform --body-file -',
                                         tool="PowerShell")), ["one two"],
                             "a PowerShell call sends its piped body")
        with self.subTest(form="body file"):
            self.assertEqual(bodies(bash("bin\\mail.cmd send --to cloud/session_b --kind inform --body-file body.md",
                                         tool="PowerShell")), ["from a file"],
                             "a PowerShell mail.cmd send reads its --body-file under the payload cwd")


class NonSendCases(unittest.TestCase):
    def test_commands_that_run_no_mail_send_send_nothing(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a mail send with a heredoc is sent")
        for cmd in ("ls -la", "git status", "echo hello", "cat <<EOF\nnot a send\nEOF"):
            with self.subTest(cmd=cmd):
                self.assertEqual(bodies(bash(cmd)), [], "a command that runs no mail send sends nothing")

    def test_a_command_that_only_quotes_the_words_sends_nothing(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a mail send with a heredoc is sent")
        for cmd in ('echo "mail send"', "grep 'mail send' notes.md", "git commit -m 'mail send'",
                    'echo "bin/mail send --to cloud/session_b --kind inform --body-file - <<EOF"', 'echo "x <<EOF"'):
            with self.subTest(cmd=cmd):
                self.assertEqual(bodies(bash(cmd)), [], "a command that only quotes mail send is no send")

    def test_mail_subcommands_other_than_send_send_nothing(self):
        self.assertEqual(bodies(heredoc_send("hi")), ["hi"], "control: a mail send with a heredoc is sent")
        for cmd in ("bin/mail read", "bin/mail read --addr cloud/session_a", "bin/mail take abc",
                    "bin/mail wait", "bin/mail status"):
            with self.subTest(cmd=cmd):
                self.assertEqual(bodies(bash(cmd)), [], "a mail subcommand other than send is no send")


class FailOpenControl(unittest.TestCase):
    """The green control: a malformed payload sends nothing, with no raise. The stub passes it by design."""

    def test_malformed_payload_sends_nothing(self):
        payloads = [None, "text", [], {}, {"tool_name": "Bash"}, {"tool_name": "Bash", "tool_input": None},
                    {"tool_name": "Bash", "tool_input": {"command": 5}},
                    {"tool_name": SEND_TOOLS[0], "tool_input": "hi"},
                    {"tool_name": "Bash", "tool_input": {"command": MAIL + " --body-file body.md"}}]
        for payload in payloads:
            with self.subTest(payload=repr(payload)[:60]):
                self.assertEqual(send_texts(payload), [], "a malformed payload fails open: no text, no raise")


if __name__ == "__main__":
    unittest.main()
