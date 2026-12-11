# section 30131
# A send names only refs that exist (decision send-message-refs-resolve). A ref is a commit sha (the token rule of the sha
# check), a pull request (`PR #N`, `PRs #N and #M`, a pull URL, this repo's `owner/repo#N`) or a PR comment link. Each one
# resolves in the owner/repo of the cwd checkout's origin. A send that names a ref that does not exist is refused, and the
# reason names each missing ref.
#
# The sends judged: SendMessage, mcp__claude-code-remote__send_message and mcp__ccd_session_mgmt__send_message (the text
# field of answered_claims.TEXT_FIELDS), and the body of a `mail send` in Bash or PowerShell (send_text.send_texts).
# Scope: the main session only. An agent's call is not judged here, and no case below sends from an agent: the old PR
# judged the main session's send_message only, and the agent-no-remote-tools rule refuses an agent's remote tools first.
#
# Every fixture here is this section's own (MRF_*): a bare repo that serves refs/pull/N/head, a repo whose origin routes to
# it through insteadOf, a repo with no origin, one whose origin routes to a missing path, a depth-1 clone, a plain folder,
# and a fake gh first on PATH. No case reaches the network. No case bounds elapsed time (test-practices P5): a long line is
# judged on its verdict, and a hang stops at the harness timeout.
FAMILY = "message-ref-missing"
MRF_RULE = "message-ref-missing"
MRF_ORIGIN = "https://github.com/o/r"
MRF_DIR = os.path.join(ROOT, "mrf")
MRF_BARE = os.path.join(MRF_DIR, "bare.git")          # the origin of MRF_REPO, through insteadOf
MRF_REPO = os.path.join(MRF_DIR, "repo")              # origin is MRF_ORIGIN, which routes to MRF_BARE
MRF_NOORIGIN = os.path.join(MRF_DIR, "noorigin")      # a repo with no remote at all
MRF_BADREMOTE = os.path.join(MRF_DIR, "badremote")    # origin routes to a path that is not there
MRF_NOREPO = os.path.join(MRF_DIR, "norepo")          # a plain folder: no git repo
MRF_DEEP = os.path.join(MRF_DIR, "deep")              # two commits; its depth-1 clone is shallow
MRF_SHALLOW = os.path.join(MRF_DIR, "shallow")        # the depth-1 clone of MRF_DEEP
MRF_GH_BIN = os.path.join(MRF_DIR, "gh-bin")          # a folder that holds the fake gh
MRF_GH_LOG = os.path.join(MRF_DIR, "gh-calls.log")    # one line per call the fake gh receives
MRF_BODIES = os.path.join(MRF_DIR, "bodies")          # --body-file texts, one file per text
MRF_PATH = MRF_GH_BIN + os.pathsep + os.environ.get("PATH", "")
MRF_LIVE_PRS = [7] + list(range(10, 31))              # the pull requests the bare repo serves; 8 and 9 are missing
MRF_TOOL_ENV = {"FAKE_GH_LOG": MRF_GH_LOG}
MRF_MADE_UP = ("8c1f0e2a7", "0123abc", "3f9a1b2c", "0b4a3831dbf5", "116087a7f825", "2c5e9a1d7f30", "7e3f0a9c1b52",
               "a40b0243", "5a0c9e71", "d1e0b7f3", "8f2b6d1e0a47", "a7c3e0f92b15",
               "9d2e4f6a0b13", "4b7d0e21", "6f1d9b2e4a07", "3c7e1d9a0f54", "3e8a1f0c5d92", "0c9a4e7b1")   # shas and mail or session ids no fixture holds
MRF_MADE_UP_40 = hashlib.sha1(b"message-ref-missing: a made-up commit").hexdigest()
MRF_DATE = "2026-01-02T03:04:05Z"                     # a fixed commit date, so each sha is the same on every run
MRF_TREE = ("bin/mail-stub", "hooks/guard.py", "lint/check.py", "tests/guard/test_x.py", "docs/notes/n.md",
            ".github/workflows/ci.yml", "skills/foo-bar/SKILL.md")  # MRF_REPO's files: one top-level folder per path term
MRF_PATH_TOP = ("bin", "hooks", "lint", "src", "tests", "docs", ".github", "skills")  # the folders MRF_REPO holds at top level
MRF_NOT_TOP = ("main", "test", "bash", "and", "either", "w", "n", "y", "pass", "client")  # first segments no folder of it has
# The fake gh. Comment 111 exists; any other comment is a 404. FAKE_GH_MODE=error is a 500, the non-404 failure.
# FAKE_GH_MODE=url404 is a 500 whose URL holds /404/, so it is not a 404 answer. FAKE_GH_MODE=all200 answers
# every comment as existing.
MRF_FAKE_GH = """#!/bin/sh
[ -n "$FAKE_GH_LOG" ] && printf '%s\\n' "$*" >> "$FAKE_GH_LOG"
if [ "$FAKE_GH_MODE" = error ]; then
  echo "gh: HTTP 500: Internal Server Error" >&2
  exit 1
fi
if [ "$FAKE_GH_MODE" = url404 ]; then
  echo "gh: HTTP 500: Internal Server Error (https://api.github.com/repos/o/r/issues/comments/404/)" >&2
  exit 1
fi
if [ "$FAKE_GH_MODE" = all200 ]; then
  for arg in "$@"; do
    case "$arg" in
      repos/o/r/issues/comments/*) printf '{"id":%s}\\n' "${arg##*/}"; exit 0 ;;
    esac
  done
fi
case " $* " in
  *" repos/o/r/issues/comments/111 "*) printf '%s\\n' '{"id":111}'; exit 0 ;;
esac
echo "gh: Not Found (HTTP 404)" >&2
exit 1
"""


def _mrf_git(where, *args, date=None):
    """One git call for a message-ref fixture. A fixed date keeps each commit's sha the same on every run."""
    env = dict(os.environ)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    done = subprocess.run([VCS, *args], cwd=where, capture_output=True, text=True, env=env)
    if done.returncode != 0:
        sys.exit("fixture setup failed in mrf_build: git %s in %r: %s" % (" ".join(args), where, done.stderr.strip()))
    return done.stdout.strip()


def _mrf_try(where, prog, *args, env=None):
    """(return code, stdout, stderr) of one command run in `where`, for the fixture's own scope checks."""
    done = subprocess.run([prog, *args], cwd=where, capture_output=True, text=True, env=env)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def _mrf_commit(where, text, message):
    write(os.path.join(where, "src", "app.py"), text)
    _mrf_git(where, "add", "-A")
    _mrf_git(where, *IDENT, "commit", "-q", "-m", message, date=MRF_DATE)
    return _mrf_git(where, "rev-parse", "HEAD")


def mrf_build():
    """The message-ref fixtures, built on first use. Each check reads the scope a case relies on before any case reads it
    (P7), so a fixture fault names itself and is not a red case."""
    os.makedirs(MRF_DIR, exist_ok=True)
    _mrf_git(MRF_DIR, "init", "-q", "--bare", MRF_BARE)
    for where in (MRF_REPO, MRF_NOORIGIN, MRF_BADREMOTE, MRF_DEEP, MRF_NOREPO):
        os.makedirs(where, exist_ok=True)
    for where in (MRF_REPO, MRF_NOORIGIN, MRF_BADREMOTE, MRF_DEEP):
        _mrf_git(where, "init", "-q", "-b", "main", ".")
    for rel in MRF_TREE:
        write(os.path.join(MRF_REPO, rel), "x = 1\n")
    head = _mrf_commit(MRF_REPO, "x = 1\n", "base")
    _mrf_commit(MRF_NOORIGIN, "x = 1\n", "base")
    _mrf_commit(MRF_BADREMOTE, "x = 1\n", "base")
    _mrf_commit(MRF_DEEP, "x = 1\n", "first")
    _mrf_commit(MRF_DEEP, "x = 2\n", "second")
    _mrf_git(MRF_REPO, "remote", "add", "origin", MRF_ORIGIN)
    _mrf_git(MRF_REPO, "config", "url.%s.insteadOf" % MRF_BARE, MRF_ORIGIN)
    _mrf_git(MRF_REPO, "push", "-q", "origin", "HEAD:refs/heads/fixture-base")
    for number in MRF_LIVE_PRS:
        _mrf_git(MRF_BARE, "update-ref", "refs/pull/%d/head" % number, head)
    _mrf_git(MRF_BADREMOTE, "remote", "add", "origin", MRF_ORIGIN)
    _mrf_git(MRF_BADREMOTE, "config", "url.%s.insteadOf" % os.path.join(MRF_DIR, "missing.git"), MRF_ORIGIN)
    _mrf_git(MRF_DIR, "clone", "-q", "--depth", "1", "file://" + slash(MRF_DEEP), MRF_SHALLOW)
    os.makedirs(MRF_GH_BIN, exist_ok=True)
    gh = os.path.join(MRF_GH_BIN, "gh")
    write(gh, MRF_FAKE_GH)
    os.chmod(gh, 0o755)
    for sha in MRF_MADE_UP + (MRF_MADE_UP_40,):
        if _mrf_try(MRF_REPO, VCS, "cat-file", "-e", sha + "^{commit}")[0] == 0:
            sys.exit("fixture setup failed in mrf_build: the made-up sha %s resolves in MRF_REPO" % sha)
    rc, listed, _ = _mrf_try(MRF_REPO, VCS, "ls-remote", "origin")
    if rc != 0 or "refs/pull/7/head" not in listed or "refs/pull/8/head" in listed or "refs/pull/9001/head" in listed:
        sys.exit("fixture setup failed in mrf_build: the origin of MRF_REPO does not serve the live refs (git exit %d)" % rc)
    rc, tops, _ = _mrf_try(MRF_REPO, VCS, "ls-tree", "--name-only", "HEAD")
    top = set(tops.split())
    if rc != 0 or not set(MRF_PATH_TOP) <= top or top & set(MRF_NOT_TOP):
        sys.exit("fixture setup failed in mrf_build: MRF_REPO's top level is not the one the path terms need (git exit %d): %r"
                 % (rc, sorted(top)))
    if _mrf_try(MRF_BADREMOTE, VCS, "ls-remote", "origin")[0] == 0:
        sys.exit("fixture setup failed in mrf_build: the origin of MRF_BADREMOTE reads, so it does not fail")
    rc, remotes, _ = _mrf_try(MRF_NOORIGIN, VCS, "remote")
    if rc != 0 or remotes:
        sys.exit("fixture setup failed in mrf_build: MRF_NOORIGIN has a remote")
    if _mrf_try(MRF_NOREPO, VCS, "config", "--local", "--get", "remote.origin.url")[0] == 0:
        sys.exit("fixture setup failed in mrf_build: MRF_NOREPO is inside a git repo")
    rc, shallow, _ = _mrf_try(MRF_SHALLOW, VCS, "rev-parse", "--is-shallow-repository")
    if shallow != "true":
        sys.exit("fixture setup failed in mrf_build: MRF_SHALLOW is not a shallow clone")
    gh_env = dict(os.environ, PATH=MRF_PATH)
    if _mrf_try(MRF_REPO, "gh", "api", "repos/o/r/issues/comments/111", env=gh_env)[0] != 0:
        sys.exit("fixture setup failed in mrf_build: the fake gh does not allow comment 111")
    rc, _, err = _mrf_try(MRF_REPO, "gh", "api", "repos/o/r/issues/comments/222", env=gh_env)
    if rc == 0 or "404" not in err:
        sys.exit("fixture setup failed in mrf_build: the fake gh does not 404 comment 222")


lazy_fixture([MRF_REPO, MRF_NOORIGIN, MRF_NOREPO, MRF_BADREMOTE, MRF_SHALLOW, MRF_GH_BIN], mrf_build)


def mrf_body(key, text):
    """The path of a --body-file that holds `text`. The case names the path at registration, so the file is written now."""
    path = os.path.join(MRF_BODIES, key + ".txt")
    write(path, text + "\n")
    return path


def mrf_forms(key, text):
    """The send forms that carry `text`, as (label, tool, tool_input): the three send tools, and a `mail send` body from a
    heredoc, an echo pipe, a here-string, a --body-file, and the PowerShell mail.cmd pipe."""
    body = mrf_body(key, text)
    to = "--to lane-a --kind inform"
    return [
        ("SendMessage", "SendMessage", {"to": "peer-lane", "message": text}),
        ("claude-code-remote send_message", "mcp__claude-code-remote__send_message",
         {"session_id": "peer-session", "message": text}),
        ("ccd send_message", "mcp__ccd_session_mgmt__send_message", {"session_id": "peer-session", "message": text}),
        ("mail send heredoc", "Bash", {"command": "bin/mail send " + to + " --body-file - <<'EOF'\n" + text + "\nEOF"}),
        ("mail send echo pipe", "Bash", {"command": 'echo "' + text + '" | bin/mail send ' + to + " --body-file -"}),
        ("mail send here-string", "Bash", {"command": "bin/mail send " + to + ' --body-file - <<< "' + text + '"'}),
        ("mail send --body-file", "Bash", {"command": "python3 bin/mail send " + to + " --body-file " + body}),
        ("PowerShell mail.cmd pipe", "PowerShell",
         {"command": 'echo "' + text + '" | bin\\mail.cmd send ' + to + " --body-file -"}),
    ]


def mrf_add(name, expected, tool, tool_input, rule=None, carries=(), lacks=(), silent=False):
    """One send case from the main session, with the fake gh first on PATH and a clean gh log per run."""
    add("message-ref-missing: " + name, expected, rule=rule, tool=tool, cwd=MRF_REPO, env_path=MRF_PATH,
        env=MRF_TOOL_ENV, carries=carries, lacks=lacks, silent=silent, **tool_input)


def mrf_run(cwd, tool, tool_input, mode=None, path=None):
    """(decision, reason, note) of one guard run for a send from `cwd`. `note` is the additionalContext of an allow that
    printed one; a refusal's reason is its permissionDecisionReason. Same environment as decide, with the given PATH."""
    path = path or MRF_PATH
    materialize_for({"cwd": cwd, "env_path": path, "tool_input": tool_input})
    env = dict(os.environ)
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_PROJECT_DIR",
                 "CLAUDE_SCRATCHPAD_BASE", "CLAUDE_CODE_REMOTE"):
        env.pop(name, None)
    env.update({"CLAUDE_CONFIG_DIR": CFG, "CLAUDE_GUARD_ROOT_PID": str(os.getpid()), "PATH": path,
                "FAKE_GH_LOG": MRF_GH_LOG})
    if mode:
        env["FAKE_GH_MODE"] = mode
    else:
        env.pop("FAKE_GH_MODE", None)
    body = json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": cwd})
    done = subprocess.run(guard_start(GUARD), input=body, capture_output=True, text=True, env=env, timeout=120)
    if done.returncode:
        return "error", "exit %d: %s" % (done.returncode, done.stderr.strip()[-200:]), ""
    out = done.stdout.strip()
    if not out:
        return "allow", "", ""
    try:
        block = json.loads(out)["hookSpecificOutput"]
    except Exception:
        return "unparsable", out[:200], ""
    if "permissionDecision" in block:
        return block["permissionDecision"], block.get("permissionDecisionReason", ""), ""
    return "allow", "", block.get("additionalContext", "")


def mrf_lines(path):
    return open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else []


def mrf_note_check(label, cwd, tool, tool_input, names=(), absent=(), once=(), mode=None, silent=False):
    """A log check of one allow. `silent`: the allow prints nothing. Otherwise its note names each of `names` and none of
    `absent`, and each of `once` appears exactly once as a whole number (so #1 is not #10)."""
    def check():
        decision, reason, note = mrf_run(cwd, tool, tool_input, mode=mode)
        if decision != "allow":
            return False, "%s: %s %s, want an allow" % (label, decision, reason[:120])
        if silent:
            if note:
                return False, "%s: the allow printed %r, want nothing" % (label, note[:160])
            return True, "%s: allowed with nothing printed" % label
        if not note:
            return False, "%s: the allow printed no note naming its unchecked refs" % label
        for name in names:
            if name not in note:
                return False, "%s: the note does not name %r: %r" % (label, name, note[:160])
        for name in absent:
            if name in note:
                return False, "%s: the note names %r, want it left out" % (label, name)
        for token in once:
            count = len(re.findall(re.escape(token) + r"(?!\d)", note))
            if count != 1:
                return False, "%s: the note names %s %d time(s), want once" % (label, token, count)
        return True, "%s: the note names what it could not check" % label
    check.__name__ = "mrf_note_" + re.sub(r"\W+", "_", label)[:40]
    return check


def mrf_cost(message):
    """(problem, git lines, gh lines) of one send from MRF_REPO, through a stand-in git that logs each call and the fake gh.
    The stand-in is proved first: a stand-in that logs nothing makes the counts meaningless, so that is the problem."""
    log, stand = _stand_in_git("mrf_cost")
    if not stand:
        return "no git on PATH, so the stand-in cannot count", [], []
    path = MRF_GH_BIN + os.pathsep + stand
    for name in (log, MRF_GH_LOG):
        if os.path.exists(name):
            os.remove(name)
    _mrf_try(MRF_REPO, VCS, "rev-parse", "HEAD", env=dict(os.environ, PATH=path))
    if "rev-parse" not in " ".join(mrf_lines(log)):
        return "the stand-in git logged no call of its own, so the counts prove nothing", [], []
    for name in (log, MRF_GH_LOG):
        if os.path.exists(name):
            os.remove(name)
    mrf_run(MRF_REPO, "SendMessage", {"to": "peer-lane", "message": message}, path=path)
    return "", mrf_lines(log), mrf_lines(MRF_GH_LOG)


def mrf_no_ref_check():
    """Control: a message with no ref starts no git and no gh process. It passes on the old code, which judges nothing."""
    problem, gits, gh = mrf_cost("Verdict: pass, nothing to name.")
    if problem:
        return False, problem
    if gits or gh:
        return False, "a message with no ref started %d git and %d gh process(es), want none: %r" % (
            len(gits), len(gh), (gits + gh)[:2])
    return True, "a message with no ref starts no git or gh process"


def mrf_pr_once_check():
    """PRs #7 and #8 together start exactly one git ls-remote, for the whole list."""
    problem, gits, _ = mrf_cost("PRs #7 and #8 are open.")
    if problem:
        return False, problem
    remotes = [line for line in gits if "ls-remote" in line]
    if len(remotes) != 1:
        return False, "%d ls-remote call(s) for PRs #7 and #8, want exactly one: %r" % (len(remotes), remotes[:2])
    return True, "PRs #7 and #8 start exactly one ls-remote"


SIX_LINKS = " ".join("https://github.com/o/r/pull/7#issuecomment-%d" % n for n in range(201, 207))


def mrf_six_check():
    """Six comment links make five gh reads, and the sixth (comment 206) is named as unchecked, not dropped."""
    if os.path.exists(MRF_GH_LOG):
        os.remove(MRF_GH_LOG)
    decision, reason, note = mrf_run(MRF_REPO, "SendMessage", {"to": "peer-lane", "message": "Links: " + SIX_LINKS + "."},
                                     mode="all200")
    calls = mrf_lines(MRF_GH_LOG)
    if len(calls) != 5:
        return False, "%d gh call(s) for six comment links, want 5" % len(calls)
    if "206" not in note:
        return False, "the sixth link, comment 206, is not named as unchecked: %r" % note[:160]
    if decision != "allow":
        return False, "%s, want allow for a link left unchecked" % decision
    return True, "six comment links make five gh calls, and the sixth is named unchecked"


# ---- the refusals: each form carries a made-up ref, and the reason names it (decision: "names each missing ref")
MRF_REFUSED = (
    ("sha", "Record link: commit 8c1f0e2a7 has the fix.", "8c1f0e2a7"),
    ("pr", "PR #8 has the fix.", "#8"),
    ("prs", "PRs 7 and 8 are open.", "#8"),
    ("pull-url", "See https://github.com/o/r/pull/8 for it.", "#8"),
    ("comment", "See https://github.com/o/r/pull/7#issuecomment-222 for the reply.", "222"),
    # A ref on a line that names this repo with no mark after it is judged here: the fix for the line above must keep it.
    ("f1-this-repo-pr", "The fix is PR #9001 in o/r, so we can drop ours.", "#9001"),
    ("f1-this-repo-sha", "The lane fix is o/r commit 3f9a1b2c, so main can take it.", "3f9a1b2c"),
)
# ---- the allows: each form carries a ref that exists, or a ref of another repo, or a quoted or non-ref text
MRF_ALLOWED = (
    ("pr-existing", "PR #7 has the fix."),
    ("bare-number", "Item #8 is open."),
    ("other-repo-pr", "acme/widgets PR #9 is ready."),
    ("quoted-line", "> lane says PR #8 merged"),
    ("comment-existing", "See https://github.com/o/r/pull/7#issuecomment-111 for the reply."),
    # A ref on a line that names another owner/repo with no mark after it is that repo's (decision send-message-refs-resolve).
    ("f1-pr-other-repo", "The fix is PR #9001 in acme/widgets, so we can drop ours."),
    ("f1-sha-other-repo", "The lane fix is acme/widgets commit 3f9a1b2c, so main can take it."),
    # A hex id after the word mail, session, id, Re or reply to names no commit. The same token after commit is refused below.
    ("mail-word-id", "Read mail 0b4a3831dbf5 before you send."),
    ("mail-colon-id", "mail: 2c5e9a1d7f30 is the reply."),
    ("reply-to-id", "Reply to 116087a7f825 is in."),
    ("re-colon-id", "Re: 7e3f0a9c1b52 has the answer."),
    ("session-word-id", "The session a40b0243 is idle."),
    ("session-colon-id", "session: 5a0c9e71 is idle."),
    ("id-word-id", "The lane id d1e0b7f3 is parked."),
    ("mixed-case-id", "MAIL 8f2b6d1e0a47 is the reply."),
)
for key, text, ref_named in MRF_REFUSED:
    for label, tool, tool_input in mrf_forms(key, text):
        mrf_add("%s, %s, is refused and named" % (label, key), "deny", tool, tool_input, rule=MRF_RULE, carries=(ref_named,))
for key, text in MRF_ALLOWED:
    for label, tool, tool_input in mrf_forms(key, text):
        mrf_add("%s, %s, is allowed" % (label, key), "allow", tool, tool_input, silent=True)

# ---- the PR forms in SendMessage text: each names a PR that the repo does not have
MRF_PR_FORMS = (
    ("PR number 8", "PR number 8 has the fix.", "#8"),
    ("PR colon", "PR: #8 has the fix.", "#8"),
    ("PR in parens", "PR (#8) has the fix.", "#8"),
    ("bold PR", "**PR** #8 has the fix.", "#8"),
    ("PR in code", "PR `#8` has the fix.", "#8"),
    ("lower-case pr", "pr #8 has the fix.", "#8"),
    ("pull request", "pull request #8 has the fix.", "#8"),
    ("number then PR", "#8 (PR) has the fix.", "#8"),
    ("PRs with spaces", "PRs #7 #8 are open.", "#8"),
    ("PRs with or", "PRs #7 or #8 are open.", "#8"),
    ("PRs with plus", "PRs #7 + #8 are open.", "#8"),
    ("PR opened colon", "PR opened: #8", "#8"),
    ("PR is", "PR is #8", "#8"),
    ("PR dash", "PR - #8", "#8"),
    ("PR comma", "PR, #8 is open", "#8"),
    ("opened the PR as", "Opened the PR as #8", "#8"),
    ("pull word", "pull #8 is open", "#8"),
    ("PR brackets", "PR [#8] is open", "#8"),
    ("second number after a PR", "PR #7 is #8.", "#8"),
    ("own repo number", "o/r#8 is open", "#8"),
    ("own repo label", "o/r: PR #8 has the fix.", "#8"),
    ("six-digit PR is", "PR is #99999", "#99999"),
    ("six-digit PR opened", "PR opened: #99999", "#99999"),
)
for label, text, ref_named in MRF_PR_FORMS:
    mrf_add("SendMessage, %s, is refused and named" % label, "deny", "SendMessage", {"to": "peer-lane", "message": text},
            rule=MRF_RULE, carries=(ref_named,))
# The pull URLs and the commit links of this repo: a made-up ref in a link is judged too.
MRF_LINK_FORMS = (
    ("pull URL without a scheme", "See github.com/o/r/pull/8 for it.", "#8"),
    ("pull URL with a files tail", "See https://github.com/o/r/pull/8/files for it.", "#8"),
    ("markdown PR link", "[PR #8](https://github.com/o/r/pull/8) merged.", "#8"),
    ("commit URL", "See https://github.com/o/r/commit/8c1f0e2a7 for it.", "8c1f0e2a7"),
    ("commit URL, 40 characters", "See https://github.com/o/r/commit/%s for it." % MRF_MADE_UP_40, MRF_MADE_UP_40[:12]),
)
for label, text, ref_named in MRF_LINK_FORMS:
    mrf_add("SendMessage, %s, is refused and named" % label, "deny", "SendMessage", {"to": "peer-lane", "message": text},
            rule=MRF_RULE, carries=(ref_named,))
# The sha forms in running text, each judged by the ref it names.
MRF_SHA_FORMS = (
    ("Head after a word", "Head 8c1f0e2a7 on lane/env-file-scope", "8c1f0e2a7"),
    ("origin main at", "Rebased on origin/main at 8c1f0e2a7.", "8c1f0e2a7"),
    ("archive branch with a colon, a sha", "archive/send-message-refs: pushed 8c1f0e2a7", "8c1f0e2a7"),
    ("label with a slash", "Done/Next: head 8c1f0e2a7", "8c1f0e2a7"),
    ("link text on this repo's commit", "Upstream fix: [0123abc](https://github.com/o/r/commit/0123abc) merged.", "0123abc"),
    ("after a > mark", "x > landed as 0123abc", "0123abc"),
    ("after a closed quote and a > mark", '"x" > landed as 0123abc', "0123abc"),
    # A commit sha is refused with 12 or 8 hex characters after commit, head, sha, at, or with no word: the mail, session and id
    # skip above is by the word before the id, not by its length.
    ("commit word, 12 hex", "Record link: commit 9d2e4f6a0b13 has the fix.", "9d2e4f6a0b13"),
    ("head word, 8 hex", "Head 4b7d0e21 has the fix.", "4b7d0e21"),
    ("sha word, 12 hex", "The sha 6f1d9b2e4a07 has the fix.", "6f1d9b2e4a07"),
    ("at word, 12 hex", "Rebased at 3c7e1d9a0f54 on the lane.", "3c7e1d9a0f54"),
    ("bare, 12 hex", "Pushed 3e8a1f0c5d92 to the lane.", "3e8a1f0c5d92"),
    # A word of mail earlier on the line does not make the commit's sha a mail id: the skip is by the word before the id.
    ("mail earlier on the line, commit word, 9 hex", "mail sent; commit 0c9a4e7b1 has the fix.", "0c9a4e7b1"),
)
for label, text, ref_named in MRF_SHA_FORMS:
    mrf_add("SendMessage, %s, is refused and named" % label, "deny", "SendMessage", {"to": "peer-lane", "message": text},
            rule=MRF_RULE, carries=(ref_named,))
# This repo's own branch prefixes, and the labels that are not repo marks, do not make the ref another repo's.
MRF_OWN_FORMS = (
    ("lane branch", "lane/send-message-refs-resolve PR #8 is open.", "#8"),
    ("archive branch with a colon", "archive/send-message-refs: PR #8 pushed.", "#8"),
    ("claude branch with a colon", "claude/fix-foo: PR #8 is open.", "#8"),
    ("handoff branch", "handoff/x PR #8 ready.", "#8"),
    ("path with a line number", "hooks/guard.py:100 PR #8 has the fix.", "#8"),
    ("origin main", "origin/main: PR #8 has the fix.", "#8"),
    ("CI/CD label", "CI/CD: PR #8 is green.", "#8"),
    ("Done/Next label", "Done/Next: PR #8 open.", "#8"),
    ("batch label", "Batch 2/3: PR #8 merged.", "#8"),
    # A pin of a known gap (decision send-message-refs-resolve, Known gaps): a capital repo with a colon mark is judged here.
    ("capital repo with a colon, judged here", "Acme/Widgets: PR #8 has the fix.", "#8"),
)
for label, text, ref_named in MRF_OWN_FORMS:
    mrf_add("SendMessage, %s, is refused and named" % label, "deny", "SendMessage", {"to": "peer-lane", "message": text},
            rule=MRF_RULE, carries=(ref_named,))
# A line that names an unmarked `a/b` token is judged when the token is a path of this repo's checkout or an English pair:
# it names no other repo, so the line's made-up PR and sha are refused. Each line names both, so the reason names both.
# MRF_PATH_TOP and MRF_NOT_TOP pin the checkout in mrf_build. The first five terms also go through a mail send heredoc.
MRF_SLASH_TERMS = (
    "bin/merge", "bin/ci-job", "bin/red-walk", "hooks/guard_merge", "lint/foo", "src/main", "tests/guard", "docs/notes",
    ".github/workflows", "skills/foo-bar", "main/stable",
    "and/or", "either/or", "w/o", "n/a", "y/n", "pass/fail", "client/server", "test/lint", "bash/sh",
)
for term in MRF_SLASH_TERMS:
    mrf_add("SendMessage, %s, with a PR and a sha, is refused and named" % term, "deny", "SendMessage",
            {"to": "peer-lane", "message": "PR #8 touches %s at 8c1f0e2a7." % term}, rule=MRF_RULE,
            carries=("#8", "8c1f0e2a7"))
for term in MRF_SLASH_TERMS[:5]:
    mrf_add("mail send heredoc, %s, with a PR and a sha, is refused and named" % term, "deny", "Bash",
            {"command": "bin/mail send --to lane-a --kind inform --body-file - <<'EOF'\nPR #8 touches %s at 8c1f0e2a7.\nEOF"
             % term}, rule=MRF_RULE, carries=("#8", "8c1f0e2a7"))
# The PR words that are not a PR: no `#`, a closing verb, an issue word, a colour, a gap of seven words, another repo.
MRF_PR_ALLOWED = (
    ("a PR with no number sign", "PR: 2500 lines changed."),
    ("a PR with a count", "PR (2500 lines) is big."),
    ("a bare number, an issue", "Issue #8 is open."),
    ("an issue of this repo", "Issue o/r#8 is open."),
    ("another repo's number sign", "acme/widgets#8 is open."),
    ("another repo with a colon", "acme/widgets: PR #8 has the fix."),
    ("a sha after another repo's path", "x/y@8c1f0e2a7"),
    ("another repo's pull URL", "See https://github.com/acme/widgets/pull/8 for the upstream change."),
    ("another repo's PR link", "Upstream fix: [PR #8](https://github.com/facebook/react/pull/8) merged."),
    ("a sha as the link text of another repo's commit", "Upstream fix: [0123abc](https://github.com/acme/widgets/commit/0123abc) merged."),
    ("a PR on a quoted line", "> lane says PR #8 merged"),
    ("a PR in a double-quoted span", 'The other lane wrote "PR #8 is green" in its report.'),
    ("an own ref in a double-quoted span", 'The other lane wrote "o/r#99999" is open in its report.'),
    ("a past-tense closing verb", "This PR closed #8."),
    ("a gerund closing verb", "This PR closing #8."),
    ("a PR closes", "This PR closes #8."),
    ("a PR fixes", "The PR fixes #8."),
    ("a closing verb before this repo's issue", "Fixes o/r#99999 when merged."),
    ("a count after a found PR", "PR #7, 12 files are open."),
    ("a digit in the gap", "PR for step 2 is #8"),
    ("an issue word in the gap", "PR for this bug is #8"),
    ("seven words in the gap", "PR for the lock in the cache today is #8"),
    ("a PR word inside a branch name", "branch msg-ref-pr-forms, see #8"),
    ("a pull with words before its number", "pull the list at #8"),
    ("a hex colour after a PR word", "PR #7 sets the background to #0b0f14."),
    ("a six-digit colour", "The PR changes the border to #000000."),
    ("an existing PR", "PR #7 is open."),
)
for label, text in MRF_PR_ALLOWED:
    mrf_add("SendMessage, %s, is allowed" % label, "allow", "SendMessage", {"to": "peer-lane", "message": text}, silent=True)
# A mail id in backticks. SendMessage only: a backtick inside the echo forms is shell text.
mrf_add("SendMessage, a mail id in backticks after mail, is allowed", "allow", "SendMessage",
        {"to": "peer-lane", "message": "The reply is in mail `a7c3e0f92b15`."}, silent=True)

# ---- mail send, the body of the command: the scanner's own cases (quotes, `#`, a lone apostrophe, a multi-line body)
mrf_add("mail send heredoc: a # heading line before PR #8 is refused", "deny", "Bash",
        {"command": "bin/mail send --to lane-a --kind inform --body-file - <<'EOF'\n# Status\nPR #8 is open.\nEOF"},
        rule=MRF_RULE, carries=("#8",))
mrf_add("mail send heredoc: a lone apostrophe on the line before PR #8 is refused", "deny", "Bash",
        {"command": "bin/mail send --to lane-a --kind inform --body-file - <<'EOF'\nOwner's note: PR #8 is open.\nEOF"},
        rule=MRF_RULE, carries=("#8",))
mrf_add("mail send heredoc: an unclosed quote on one body line does not hide PR #8 on the next", "deny", "Bash",
        {"command": 'bin/mail send --to lane-a --kind inform --body-file - <<\'EOF\'\nHe wrote "hello\nPR #8 is open.\nEOF'},
        rule=MRF_RULE, carries=("#8",))
mrf_add("mail send echo pipe: a # inside the echo's quotes is body text, and PR #8 is refused", "deny", "Bash",
        {"command": 'echo "# PR #8 is open" | bin/mail send --to lane-a --kind inform --body-file -'},
        rule=MRF_RULE, carries=("#8",))
mrf_add("mail send: a shell comment naming PR #8 is no body, and is allowed", "allow", "Bash",
        {"command": "# note: PR #8 is open\nbin/mail send --to lane-a --kind inform --body-file - <<'EOF'\nok\nEOF"},
        silent=True)
mrf_add("mail send: an echo that only quotes mail send runs no send, and is allowed", "allow", "Bash",
        {"command": 'echo "bin/mail send --to lane-a --body-file - Record link: commit 8c1f0e2a7"'}, silent=True)
mrf_add("mail send: a sha in --to is no body text, and is allowed", "allow", "Bash",
        {"command": "bin/mail send --to 8c1f0e2a7 --kind inform --body-file - <<'EOF'\nok\nEOF"}, silent=True)
mrf_add("mail read: a sha in a read names no send, and is allowed", "allow", "Bash",
        {"command": "bin/mail read 8c1f0e2a7"}, silent=True)
mrf_add("mail send: a --body-file that is missing sends nothing, and is allowed", "allow", "Bash",
        {"command": "bin/mail send --to lane-a --kind inform --body-file /nonexistent-message-ref/body.txt"}, silent=True)

# ---- long lines: the verdict only, no elapsed-time bound
mrf_add("4,000 distinct PR numbers on one line: PR #1, which is missing, is refused", "deny", "SendMessage",
        {"to": "peer-lane", "message": " ".join("PR #%d" % n for n in range(1, 4001))}, rule=MRF_RULE, carries=("#1",))
mrf_add("40,000 PR words with no # on one line are allowed", "allow", "SendMessage",
        {"to": "peer-lane", "message": "PR " * 40000}, silent=True)
mrf_add("PR #8 after 4,000 PR words with no # is refused", "deny", "SendMessage",
        {"to": "peer-lane", "message": "PR " * 4000 + "#8"}, rule=MRF_RULE, carries=("#8",))
mrf_add("3,000 own refs after a long prefix: o/r#1, which is missing, is refused", "deny", "SendMessage",
        {"to": "peer-lane", "message": "lane note here, see the plan " * 2300
         + " ".join("o/r#%d" % n for n in range(1, 3001))}, rule=MRF_RULE, carries=("#1",))

# ---- fail open: the call is allowed, and its note names each ref it could not check (no permissionDecision)
MRF_TWENTY_ONE_PRS = "PRs " + ", ".join("#%d" % n for n in range(10, 31)) + " are open."
MRF_TWENTY_ONE_SHAS = "Shas: " + " ".join("d1e%04x" % n for n in range(1, 22))
MRF_FIFTY = " ".join("PR #%d" % n for n in range(1, 51))
MRF_FIFTY_TOKENS = tuple("#%d" % n for n in range(1, 51))
LOG_CHECKS_EXTRA.append(("message-ref-missing: a message with no ref starts no git or gh process",
                         mrf_no_ref_check))
LOG_CHECKS_EXTRA.append(("message-ref-missing: PRs #7 and #8 start exactly one git ls-remote", mrf_pr_once_check))
LOG_CHECKS_EXTRA.append(("message-ref-missing: six comment links make five gh calls, and the sixth is named unchecked",
                         mrf_six_check))
for label, cwd, text, names, absent, once, mode, silent in (
    ("a made-up sha in a shallow clone is allowed, and named", MRF_SHALLOW, "Rebased on 8c1f0e2a7.", ("8c1f0e2a7",), (), (), None, False),
    ("a PR in a repo with no origin is allowed, and named", MRF_NOORIGIN, "PR #8 has the fix.", ("#8",), (), (), None, False),
    ("a made-up sha in a folder that is no git repo is allowed, and named", MRF_NOREPO, "Record link: commit 8c1f0e2a7 has the fix.",
     ("8c1f0e2a7",), (), (), None, False),
    ("a PR and a comment link in a folder that is no git repo are not named, only the sha is",
     MRF_NOREPO, "See https://github.com/o/r/pull/7#issuecomment-222 and PR #8 for it, at 8c1f0e2a7.",
     ("8c1f0e2a7",), ("#8", "222"), (), None, False),
    ("a PR in a folder that is no git repo is allowed with nothing printed", MRF_NOREPO, "PR #8 has the fix.", (), (), (), None, True),
    ("a gh 500 on comment 222 is allowed, and the note names 222", MRF_REPO,
     "See https://github.com/o/r/pull/7#issuecomment-222 for the reply.", ("222",), (), (), "error", False),
    ("a gh 500 whose URL holds /404/ leaves comment 333 unchecked, and the note names it", MRF_REPO,
     "See https://github.com/o/r/pull/7#issuecomment-333 for the reply.", ("333",), (), (), "url404", False),
    ("an ls-remote that fails is allowed, and the note names PR #7", MRF_BADREMOTE, "PR #7 has the fix.", ("#7",), (), (), None, False),
    ("21 made-up shas in a shallow clone: the 21st, d1e0015, is named, not dropped", MRF_SHALLOW, MRF_TWENTY_ONE_SHAS,
     ("d1e0015",), (), (), None, False),
    ("21 PRs in one message: the 21st, #30, is named as unchecked", MRF_REPO, MRF_TWENTY_ONE_PRS, ("#30",), (), (), None, False),
    ("fifty refs with no origin are each named once in the note", MRF_NOORIGIN, MRF_FIFTY, (), (), MRF_FIFTY_TOKENS, None, False),
    ("PR #8 twice on one line is named once in the note", MRF_NOORIGIN, "PR #8 and PR #8", (), (), ("#8",), None, False),
):
    LOG_CHECKS_EXTRA.append(("message-ref-missing: " + label,
                             mrf_note_check(label, cwd, "SendMessage", {"to": "peer-lane", "message": text},
                                            names=names, absent=absent, once=once, mode=mode, silent=silent)))
