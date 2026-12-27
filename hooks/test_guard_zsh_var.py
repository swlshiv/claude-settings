#!/usr/bin/env python3
"""Cases for the guard's zsh-var-modifier rule: in zsh, a bare `$NAME:` before some letters is read as a modifier.

    python3 hooks/test_guard_zsh_var.py

The rule refuses a Bash command of a zsh session that holds an unbraced `$NAME:<modifier>` zsh would expand, and its
remedy names `${NAME}:`.

THE LETTER LIST: what zsh does with `$V:<c>`. To check a character, run `zsh -fc` with `V` set and compare the output
of `print -r -- $V:<c><text>`, bare and inside double quotes, with the value followed by `:<c><text>`. Use several
values of V and several following texts.
- Always changes: a c e h l q r s t u A P Q (the `:<letter>` is eaten even when the value looks the same).
- f g w are prefixes: they change the text only when a modifier follows (`:from`, `:gh`), not `:force`, `:go`, `:wip`.
- F and W take delimiters. `:Force` is left as it is; their delimiter forms are not pinned here.
- Every other letter, every digit and `/` leave the text as it is.
- `$1 $0 $@ $* $# $? $$ $! $- $_` and `$V[1]` are cut the same way.
The cases run no zsh: CI legs need not have it. The tables below hold the list.

The session's shell is read from the guard process's environment: CLAUDE_CODE_SHELL when set, else SHELL. Each case
sets both or removes them, so no case reads the caller's shell. A PowerShell call is never zsh.
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.environ.get("GUARD_UNDER_TEST") or os.path.join(HERE, "guard.py")
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: every temp path comes from this run's folder
import tracked_tree  # noqa: E402  the one tree remover (testing/tracked_tree.py)

RUN_FOLDER = _test_temp.run_folder()  # test-temp-standard: one run folder per test run, removed at teardown
RULE = "zsh-var-modifier"
ZSH = "/bin/zsh"
BASH = "/bin/bash"
STRIPPED = ("SHELL", "CLAUDE_CODE_SHELL", "CLAUDE_CODE_REMOTE", "CLAUDE_CODE_SESSION_ID",
            "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_PROJECT_DIR", "CLAUDE_AGENT_ID", "GH_REPO", "MUTATE_ONLY")

ALWAYS = "acehlqrstuAPQ"
NEVER = "bdijkmnopvxyzBCDEGHIJKLMNORSTUVXYZ0123456789"


def tearDownModule():
    tracked_tree.rm_tree(RUN_FOLDER)


def judge(command, tool="Bash", shell=ZSH, claude_shell=None):
    """(decision, reason) of one guard run on `command`. A run with no permissionDecision is an allow."""
    env = {k: v for k, v in os.environ.items() if k not in STRIPPED and not k.startswith("GUARD_")}
    if shell:
        env["SHELL"] = shell
    if claude_shell:
        env["CLAUDE_CODE_SHELL"] = claude_shell
    body = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command},
            "cwd": RUN_FOLDER, "session_id": "zsh-var-session"}
    with _test_temp.isolated_config(RUN_FOLDER) as config:
        env["CLAUDE_CONFIG_DIR"] = config
        done = subprocess.run([sys.executable, GUARD], input=json.dumps(body), capture_output=True, text=True,
                              env=env, timeout=120)
    if done.returncode != 0:
        raise RuntimeError("the guard exited %d: %s" % (done.returncode, done.stderr[-500:]))
    if not done.stdout.strip():
        return "allow", ""
    block = json.loads(done.stdout)["hookSpecificOutput"]
    return block.get("permissionDecision", "allow"), block.get("permissionDecisionReason", "")


class ZshVarModifierCase(unittest.TestCase):
    def refused(self, command, name, **how):
        decision, reason = judge(command, **how)
        self.assertEqual(decision, "deny", "not refused: %r" % command)
        self.assertIn(RULE, reason, "refused by another rule: %r" % command)
        self.assertIn("${%s}:" % name, reason, "the remedy does not name the braced form: %r" % command)

    def allowed(self, command, **how):
        decision, reason = judge(command, **how)
        self.assertEqual(decision, "allow", "false alarm on %r: %s" % (command, reason))

    def live(self):
        """Scope before subject (P7): the rule is live, so the allow rows below do not pass by its absence."""
        self.refused("echo $V:refs", "V")

    def refuse_rows(self, rows):
        for command, name in rows:
            with self.subTest(command=command):
                self.refused(command, name)

    def allow_rows(self, rows):
        self.live()
        for command in rows:
            with self.subTest(command=command):
                self.allowed(command)

    def test_the_commands_that_broke_are_refused(self):
        self.refuse_rows([
            ("git push origin $B:refs/heads/x", "B"),
            ('merge 1 --fix-check "$A:reviewer:sonnet:PASS"', "A"),
            ('git push origin "origin/$b:refs/heads/archive/$b" 2>&1 | tail -1; git push origin --delete $b', "b"),
        ])

    def test_every_modifier_letter_is_refused(self):
        self.refuse_rows([("echo $V:%srest" % letter, "V") for letter in ALWAYS] + [
            ("echo $V:s/x/y/", "V"),
            ("echo $V:from", "V"),          # f before a modifier
            ("echo $V:gh", "V"),            # g before a modifier
            ("echo $V:wa", "V"),            # w before a modifier
            ("docker push $IMG:latest", "IMG"),
            ("echo ${HOME} $file:t", "file"),   # meant or not, the text cannot tell: `${file:t}` says it is meant
            ("echo $file:h", "file"),
        ])

    def test_positional_and_special_names_are_refused(self):
        self.refuse_rows([("echo $%s:refs" % name, name) for name in ("1", "0", "@", "?", "_")])

    def test_refused_after_a_joiner_and_inside_a_substitution(self):
        self.refuse_rows([
            ("true && echo $A:refs", "A"),
            ("true; echo $A:refs", "A"),
            ("true\necho $A:refs", "A"),
            ("echo x | grep $A:refs", "A"),
            ("x=$(echo $A:refs)", "A"),
            ('echo "$(echo $A:refs)"', "A"),
            ("echo $A:refs$(date)", "A"),
            ("cat <<EOF\n$(echo $A:refs)\nEOF", "A"),
            ("cat <<\\EOF\nx\nEOF\necho $A:refs", "A"),
        ])

    def test_quotes_and_comment_openers_hide_no_later_word(self):
        self.refuse_rows([
            ('echo "it\'s $A:refs"', "A"),
            ('echo "it\'s" && echo $A:refs', "A"),
            ('echo "# not a comment" $A:refs', "A"),
            ("echo '/* //' && echo $A:refs", "A"),
            ("echo 'one\ntwo # three\n' && echo $A:refs", "A"),
            ('echo "one\n$A:refs\n"', "A"),
        ])

    def test_text_zsh_does_not_expand_is_allowed(self):
        self.allow_rows([
            "echo '$A:refs'",
            "echo \\$A:r",
            'echo "\\$A:r"',
            "cat <<'EOF'\n$A:refs\nEOF",
            "cat <<\\EOF\n$A:refs\nEOF",
            "cat <<'END-OF-MSG'\n$A:refs\nEND-OF-MSG",
            "cat <<'END.X'\n$A:refs\nEND.X",
            'cat <<"END-X"\n$A:refs\nEND-X',
            "echo ok  # $A:refs",
            "echo 'one\n$A:refs\n'",
            "bash -c 'git push origin $B:refs/heads/x'",
        ])

    def test_the_braced_form_is_allowed(self):
        self.allow_rows([
            "git push origin ${B}:refs/heads/x",
            'echo "${A}:reviewer:sonnet:PASS"',
            "echo ${file:t}",
        ])

    def test_a_colon_that_changes_nothing_is_allowed(self):
        self.allow_rows(["echo $V:%s/p/q/" % char for char in NEVER] + [
            "curl http://$HOST:8080/x",
            "export PATH=$PATH:/x",
            "echo $V:/x",
            "echo $V::r",
            "echo $V : r",
            "echo $V:force $V:fix $V:go $V:gitx $V:wip $V:Force",
            'echo "$V: read"',
            "echo $A$(date):refs",   # the colon follows the substitution, not the name
        ])

    def test_a_session_that_is_not_zsh_is_allowed(self):
        self.live()
        for label, how in (("SHELL is bash", {"shell": BASH}),
                           ("no shell is named", {"shell": None}),
                           ("CLAUDE_CODE_SHELL names bash over SHELL", {"claude_shell": BASH}),
                           ("a PowerShell call", {"tool": "PowerShell"})):
            with self.subTest(label):
                self.allowed("echo $V:refs", **how)

    def test_a_zsh_shell_named_another_way_is_refused(self):
        for label, how in (("zsh at another path", {"shell": "/opt/homebrew/bin/zsh"}),
                           ("CLAUDE_CODE_SHELL names zsh over SHELL", {"shell": BASH, "claude_shell": ZSH})):
            with self.subTest(label):
                self.refused("echo $V:refs", "V", **how)


if __name__ == "__main__":
    unittest.main()
