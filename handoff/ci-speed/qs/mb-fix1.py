"""Cases for the round 1 findings of lane start-attaches-mailbox."""


def edit(path, pairs):
    s = open(path, encoding="utf-8").read()
    for old, new in pairs:
        assert s.count(old) == 1, (path, s.count(old), old[:90])
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(s)


edit("hooks/test_guard_inject.py", [
    ('Grant line, brief line, switch line, lease line, then `body`."""',
     'Grant line, brief line, switch line, lease line, mailbox line, then `body`."""'),
    ('shared_names.lane_lease_line(shared_names.step_lease_name(slug), topic)] + ([body] if body else []))',
     'shared_names.lane_lease_line(shared_names.step_lease_name(slug), topic),\n'
     '                      shared_names.lane_mail_line()] + ([body] if body else []))'),
    ('"enterworktree" not in words and "lease" not in words,',
     '"enterworktree" not in words and "lease" not in words\n'
     '                               and "mailbox" not in words,'),
])
edit("hooks/test_mail.py", [
    ('''        self.assertNotIn("add_repo", self.unknown_line(lost))
''', '''        self.assertNotIn("add_repo", self.unknown_line(lost))
        self.assertNotIn("add_repo", self.unknown_line("error: cannot open mail.git/FETCH_HEAD: Permission denied\\n"),
                         "a local file that git may not open is no refused repository")
'''),
])
edit("lint/test_lane_start.py", [
    ('''                         "a lane start names another mailbox than the one the mail tool reads")
''', '''                         "a lane start names another mailbox than the one the mail tool reads")
        with open(os.path.join(REPO, "hooks", "session_start.sh"), encoding="utf-8") as handle:
            self.assertIn("`%s`" % shared_names.MAILBOX_SLUG, handle.read(), "the start line for mail names another mailbox")
'''),
])
