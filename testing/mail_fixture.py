"""The `mail` calls and output lines a transcript fixture holds, in the forms bin/mail prints (`send` and `status`). No
constant of the tool holds these lines, so they live here, one home for the hook and lint suites."""
import os
import sys
from pathlib import Path

MAIL_ID = "0a1b2c3d4e5f"


def cache_env(folder, stored=(), replies=()):
    """The env of a session whose local mail cache, under `folder`, holds `stored`: (address, mail id, body, box), box
    "mail" for an open mail and "done" for a taken one; and `replies`: (address, mail id, sender, re id or "-", body), each
    an open mail of kind reply. MAILBOX_REPO names no store, so a fetch cannot succeed. The cache
    is hooks/test_mail.py's Store, a bare repo with the mail ref."""
    hooks = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    from test_mail import Store
    os.makedirs(folder, exist_ok=True)
    cache = Store(folder, "mail-cache")
    for addr, mid, body, box in stored:
        cache.seed(addr, mid, "request", "cloud/session_me", body, folder=box)
    for addr, mid, sender, re_id, body in replies:
        cache.seed(addr, mid, "reply", sender, body, re_id=re_id)
    return {"MAILBOX_CACHE": cache.path, "MAILBOX_REPO": Path(os.path.join(folder, "no-store.git")).as_uri()}


def status_after_take(folder, addr, sender, taker, mid=MAIL_ID):
    """What the real `mail status <mid>` prints once the cloud session `taker` has taken, with the real `mail take`, a
    mail to the role address `addr` of acme/widgets that the cloud session `sender` sent. Both are the part after
    `session_`. The store is seeded, so the mail has the fixed id."""
    hooks = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    from test_mail import Machine, Store, combined, run_cli
    os.makedirs(folder)
    store = Store(folder)
    store.seed(addr, mid, "request", "cloud/session_" + sender, "Two ways")
    machine = Machine(folder, "taker", store.url, "cse_" + taker, origin="https://github.com/acme/widgets.git")
    for command in (("take", "--addr", addr, mid), ("status", mid)):
        done = run_cli(machine, *command)
        assert done.returncode == 0, "scope: mail %s failed: %s" % (command[0], combined(done))
    return done.stdout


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
