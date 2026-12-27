"""Add the red cases of lane start-attaches-mailbox to lint/test_lane_start.py and hooks/test_mail.py."""
p = "lint/test_lane_start.py"
s = open(p, encoding="utf-8").read()


def sub(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


sub('''from shared_names import LANE_BRIEF_LINE, lane_brief_first_line, step_lease_name  # noqa: E402  their one home; stdlib only
''', '''import shared_names  # noqa: E402  stdlib only
from shared_names import LANE_BRIEF_LINE, lane_brief_first_line, step_lease_name  # noqa: E402  their one home; stdlib only
''')
sub('''    def test_a_topic_that_starts_with_a_dash_is_passed_as_topic_equals_so_the_lease_tool_reads_it_as_the_value(self):
''', '''    def test_the_line_before_the_brief_tells_the_session_to_attach_the_mailbox_and_wait_for_mail(self):
        # A session that create_session starts holds only its source_url's repository, so its mail reads "unknown" until it attaches
        # the mailbox itself (owner, 03:01 and 03:02 CST Dec 25, 2026: "session mailbox", in each session a session starts).
        for repo, brief in ((OWNER_REPO, "Do the task.\\n"), ("compassdc/q_max", "Do the task.\\n"), (OWNER_REPO, "")):
            with self.subTest(repo=repo, brief=brief):
                lines = self.start("--repo", repo, brief_text=brief)["prompt"].splitlines()
                self.assertGreater(len(lines), 4, "the prompt ends at the lease line: nothing tells the session to attach the mailbox")
                line = lines[4]
                for part in ("`add_repo`", "owner `swlshiv`", "repo `session-mailbox`", "access `push`"):
                    self.assertIn(part, line, "the prompt's fifth line does not name %s" % part)
                self.assertLess(line.index("`add_repo`"), line.index("mail wait"), "the wait for mail comes before the attach")
                self.assertEqual(lines[5:], brief.splitlines(), "the brief does not follow the mailbox line")

    def test_a_topic_that_starts_with_a_dash_is_passed_as_topic_equals_so_the_lease_tool_reads_it_as_the_value(self):
''')
sub('''    def test_the_helper_takes_the_step_lease_name_from_shared_names(self):
''', '''    def test_the_mailbox_name_is_the_one_that_settings_give_every_session(self):
        with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
            address = json.load(handle)["env"]["MAILBOX_REPO"]
        self.assertEqual("https://github.com/%s.git" % getattr(shared_names, "MAILBOX_SLUG", None), address,
                         "a lane start names another mailbox than the one the mail tool reads")

    def test_the_helper_takes_the_step_lease_name_from_shared_names(self):
''')
open(p, "w", encoding="utf-8", newline="\n").write(s)

p = "hooks/test_mail.py"
s = open(p, encoding="utf-8").read()
sub('''class Cost(MailCase):
    def test_unchanged_mailbox_starts_one_git_process_and_writes_no_file(self):
''', '''class RefusedLogin(MailCase):
    """A cloud session reaches only the repositories attached to it. One started on another repository reads its mail as
    unknown until it attaches the mailbox, so that line names the act. git is replaced: each case gives its stderr."""
    MAILBOX = "https://github.com/swlshiv/session-mailbox.git"
    NO_LOGIN = "fatal: could not read Username for 'https://github.com': terminal prompts disabled\\n"
    REFUSED = (
        ("no login", NO_LOGIN),
        ("a 403", "fatal: unable to access '%s/': The requested URL returned error: 403\\n" % MAILBOX),
        ("a hidden repository", "remote: Repository not found.\\nfatal: repository '%s/' not found\\n" % MAILBOX),
    )

    def env(self, repo=MAILBOX, cloud=True):
        self.counter += 1
        machine = Machine(self.case, "m%d" % self.counter, repo, session="sess-b")
        if cloud:
            machine.env["CLAUDE_CODE_REMOTE"] = "true"
        return machine

    def unknown_line(self, err, **where):
        with mock.patch.object(MAIL_MODULE, "git", lambda *args, **kwargs: (128, "", err)):
            lines = turn(self.env(**where))
        self.assertEqual(len(lines), 1, "a refused read printed %d lines, not one: %r" % (len(lines), lines))
        self.assertTrue(lines[0].startswith(UNKNOWN), "a refused read is not 'mail unknown:': %r" % lines)
        return lines[0]

    def assert_names_the_attach(self, text, owner="swlshiv", repo="session-mailbox"):
        for part in ("`add_repo`", "owner `%s`" % owner, "repo `%s`" % repo, "access `push`"):
            self.assertIn(part, text, "a cloud session with no access to the mailbox is not told %s: %r" % (part, text))

    def test_a_cloud_turn_with_no_access_names_the_attach(self):
        for name, err in self.REFUSED:
            with self.subTest(name):
                self.assert_names_the_attach(self.unknown_line(err))

    def test_the_attach_names_the_repository_of_the_address(self):
        self.assert_names_the_attach(self.unknown_line(self.NO_LOGIN, repo="https://github.com/other/box"), "other", "box")

    def test_a_cloud_push_with_no_access_names_the_attach(self):
        for name, err in self.REFUSED:
            with self.subTest(name), mock.patch.object(MAIL_MODULE, "git", lambda *args, **kwargs: (128, "", err)):
                with self.assertRaises(MAIL_MODULE.MailError) as raised:
                    MAIL_MODULE.push(self.env().env, "0" * 40)
                self.assert_names_the_attach(str(raised.exception))

    def test_a_local_session_keeps_the_short_reason(self):
        self.assertEqual(self.unknown_line(self.NO_LOGIN, cloud=False), UNKNOWN + "auth")
        for name, err in self.REFUSED:
            with self.subTest(name):
                self.assertNotIn("add_repo", self.unknown_line(err, cloud=False))

    def test_a_cloud_read_that_fails_for_another_cause_names_no_attach(self):
        lost = "fatal: unable to access '%s/': Could not resolve host: github.com\\n" % self.MAILBOX
        self.assertNotIn("add_repo", self.unknown_line(lost))
        self.assertNotIn("add_repo", self.unknown_line(self.NO_LOGIN, repo="https://git.example.invalid/box.git"),
                         "add_repo attaches a GitHub repository only")


class Cost(MailCase):
    def test_unchanged_mailbox_starts_one_git_process_and_writes_no_file(self):
''')
open(p, "w", encoding="utf-8", newline="\n").write(s)
