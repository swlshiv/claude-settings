"""The `mail` calls and output lines a transcript fixture holds, in the forms bin/mail prints (`send` and `status`). No
constant of the tool holds these lines, so they live here, one home for the hook and lint suites."""

MAIL_ID = "0a1b2c3d4e5f"


def send_command(addr, body):
    """A `mail send` to `addr` whose body comes on stdin from a heredoc."""
    return "~/.claude/bin/mail send --to %s --kind request --body-file - <<'EOF'\n%s\nEOF" % (addr, body)


def sent_out(addr, mid=MAIL_ID):
    return "sent %s to %s\nnot received until taken: `mail status %s`" % (mid, addr, mid)


def status_command(mid=MAIL_ID):
    return "~/.claude/bin/mail status " + mid


def taken_out(by, mid=MAIL_ID):
    return "%s taken 2026-12-26T19:00:00Z by %s" % (mid, by)


def open_out(mid=MAIL_ID):
    return "%s open" % mid
