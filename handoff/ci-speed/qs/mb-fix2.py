"""The fixes for the round 1 findings of lane start-attaches-mailbox, and the grant's home."""


def edit(path, pairs):
    s = open(path, encoding="utf-8").read()
    for old, new in pairs:
        assert s.count(old) == 1, (path, s.count(old), old[:90])
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(s)


edit("hooks/guard_inject.py", [
    ("                          lane_lease_lead, lane_source_repo, lane_switch_line, step_lease_name)",
     "                          lane_lease_lead, lane_mail_line, lane_source_repo, lane_switch_line, step_lease_name)"),
    ("`first`, and the switch and lease lines of that brief line's step.\"\"\"",
     "`first`, the switch and lease lines of that brief line's step, and the mailbox line.\"\"\""),
    ("if not (line.strip() in (first, switch) or", "if not (line.strip() in (first, switch, lane_mail_line()) or"),
])
edit("hooks/mail.py", [
    ('''NO_ACCESS = re.compile(r"returned error: 40[13]\\b|''',
     '''NO_ACCESS = re.compile(r"Authentication failed|could not read (Username|Password)|returned error: 40[13]\\b|'''),
    ('''or not slug or not (text == "auth" or NO_ACCESS.search(stderr or "")):''',
     '''or not slug or not NO_ACCESS.search(stderr or ""):'''),
])
edit("docs/decisions/session-messages.md", [
    ("Two lines name that act: the one that `bin/lane-start` prints after the lease line (`lane_mail_line` in `hooks/shared_names.py`), and the",
     "Three lines name that act: the start line above, the one that `bin/lane-start` prints after the lease line, for any repository (`lane_mail_line` in `hooks/shared_names.py`), and the"),
])
edit("docs/decisions/agent-model-cap.md", [
    ("`own-747-role-layout`, page item 747) | medium, the same ruling |\n| safety-classifier fallback",
     "`own-747-role-layout`, page item 747) | medium, the same ruling |\n"
     "| child clean-up session: a cloud session that the CI speed lane (cloud) starts to clean up a child repo (q_max, ios-adblock, degen, banchi, mailaudit, home); overrides the lane row above, ends with that job, and covers no other session | opus, the owner's grant of 2026-12-25 03:03 CST: \"you're granted for the sessions you spawn to be Opus 5.6 Medium with Ultracode on for each of the child ones that you end up spawning (if ure able to do so)\", and 03:04 CST: \"(for the purposes of this job/request of cleaning up the kids)\" | medium, the same grant, with Ultracode on where the start can set it |\n"
     "| safety-classifier fallback"),
])
p = ".claude/CLAUDE.md"
lines = open(p, encoding="utf-8").read().splitlines(True)
assert lines[-1].startswith("- **Opus for the child clean-up sessions**")
lines[-1] = ("- **Opus for the child clean-up sessions** (owner, 2026-12-25 03:03 and 03:04 CST; ends with that job). The CI speed lane (cloud) "
             "may start the cloud session that cleans up a child repo on model Opus 5.6 at medium effort, with Ultracode on. His words and the "
             "repos: decision `agent-model-cap`, the row \"child clean-up session\". It covers no other session and no other job.\n")
open(p, "w", encoding="utf-8", newline="\n").write("".join(lines))
