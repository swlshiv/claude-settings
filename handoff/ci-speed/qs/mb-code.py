"""The code of lane start-attaches-mailbox."""


def edit(path, pairs):
    s = open(path, encoding="utf-8").read()
    for old, new in pairs:
        assert s.count(old) == 1, (path, s.count(old), old[:90])
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(s)


edit("hooks/shared_names.py", [('''def lane_head_refs(slug: str) -> tuple[str, str]:
''', '''MAILBOX_SLUG = "swlshiv/session-mailbox"  # the repository of settings.json's MAILBOX_REPO, which lint/test_lane_start.py compares


def mailbox_attach(slug: str = MAILBOX_SLUG) -> str:
    """The act that gives a cloud session its mail: a session reaches only the repositories attached to it, and no setup
    script or variable can attach one (docs/decisions/session-messages.md)."""
    return "call `add_repo` with owner `%s`, repo `%s` and access `push`" % tuple(slug.split("/"))


def lane_mail_line() -> str:
    """The prompt line that follows the lease line: create_session gives a session its source_url's repository only."""
    return ("Then attach the mailbox, since this session starts with its own repository only: " + mailbox_attach() + ". No clone is needed. "
            "Then keep `~/.claude/bin/mail wait` running in the background.")


def lane_head_refs(slug: str) -> tuple[str, str]:
''')])
edit("bin/lane-start", [
    ('''    lane_brief_first_line, lane_brief_line, lane_lease_line, lane_lease_lead, lane_source_repo, lane_switch_line,
    step_lease_name,
''', '''    lane_brief_first_line, lane_brief_line, lane_lease_line, lane_lease_lead, lane_mail_line, lane_source_repo, lane_switch_line,
    step_lease_name,
'''),
    ('''                             lane_lease_line(step_lease_name(slug), topic)] + ([body] if body else [])),
''', '''                             lane_lease_line(step_lease_name(slug), topic), lane_mail_line()] + ([body] if body else [])),
'''),
])
edit("hooks/mail.py", [
    ('''import git_reads  # noqa: E402  the one home of git's lock-loss text
''', '''import git_reads  # noqa: E402  the one home of git's lock-loss text
import shared_names  # noqa: E402  the one home of the act that attaches the mailbox
'''),
    ('''def must(args, env, cache=None, timeout=None, input_text=None, run=None):
''', '''def refusal(stderr, env):
    """`reason`, and for a cloud session that GitHub refused, the act that attaches the mailbox. Such a session reaches only the
    repositories attached to it, and GitHub answers for any other one as for a wrong login or a missing repository."""
    text = reason(stderr)
    slug = shared_names.lane_source_repo({"source_url": env.get("MAILBOX_REPO")})
    if env.get("CLAUDE_CODE_REMOTE") != "true" or not slug or not (text == "auth" or NO_ACCESS.search(stderr or "")):
        return text
    return "%s. This cloud session has no access to the mailbox: %s. Then start `~/.claude/bin/mail wait` in the background." % (
        text, shared_names.mailbox_attach(slug))


def must(args, env, cache=None, timeout=None, input_text=None, run=None):
'''),
    ('''    if code:
        raise MailError(reason(err))
    # git exits 0 when''', '''    if code:
        raise MailError(refusal(err, env))
    # git exits 0 when'''),
    ('''        return False
    raise MailError(reason(err))
''', '''        return False
    raise MailError(refusal(err, env))
'''),
    ('''FETCH_TRIES = 3
''', '''NO_ACCESS = re.compile(r"returned error: 40[13]\\b|[Rr]epository not found|repository '[^']*' not found")  # git's words for a refused repository
FETCH_TRIES = 3
'''),
])
edit("docs/decisions/session-messages.md", [
    ('''relayed by his Mac session: "what script if any at all should i still have to give cloud sesisons btw?"
''', '''relayed by his Mac session: "what script if any at all should i still have to give cloud sesisons btw?"
A cloud session reaches only the repositories attached to it. The app attaches the ones picked when he starts a session there. `create_session` attaches its `source_url` alone, also in an environment whose Repositories list names the mailbox (seen Dec 25, 2026: two child sessions of one lane). A setup script runs before the session's tools exist, and no variable or saved key gives access to a GitHub repository. So the session attaches the mailbox itself, with `add_repo`, which `settings.json` allows. Two lines name that act: the one that `bin/lane-start` prints after the lease line (`lane_mail_line` in `hooks/shared_names.py`), and the `mail unknown` line of a cloud session that GitHub refused (`refusal` in `hooks/mail.py`), which each prompt shows until it is done. Before, that line read `auth` alone, and a child session went about 90 minutes without mail. Owner, 03:01 and 03:02 CST Dec 25, 2026: "you need to spawn the sessions like the one u just spawned for q_max you need to tell them to add session mailbox and claude-settings into their environment too i think apparently", then "I think it only needs session mailbox not claude-settings". Cost: no process and no file.
'''),
])
