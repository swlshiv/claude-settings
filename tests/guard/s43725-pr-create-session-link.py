# section 43725
FAMILY = "pr-create-session-link"
#
# `pr-create-session-link`. An MCP create call for a pull request, in any repo and from a session with a known id, is refused
# unless its body holds this session's line: `Session: https://claude.ai/code/<id>` from a cloud session, `Session: <local id>`
# from a desktop session (its CLAUDE_CODE_HOST_SESSION_ID). Ruling of 20:48 CST Dec 13 2026: every pull request names its session.
# The merge tool reads that line at a standing draft's confirm and at take-out (merge/merge.py own_session_link), so a body
# without it fails only later. The refusal names the line to add, so the fix costs one retry at creation.
#
# THE FIXTURES. STAMPREPO and STAMPNOBLOCK, from section 13406, are reused and not rebuilt (one home). STAMPREPO's stamp holds a
# `merge` block, so it is a merge-tool repo. STAMPNOBLOCK's stamp holds none. Each case names its session through `env`:
# CLAUDE_CODE_REMOTE_SESSION_ID=cse_x reads as session_x, and CLAUDE_CODE_HOST_SESSION_ID=local_<uuid> names a desktop session.
# decide() drops the runner's own ids, so no case sees a stray one.
# Each case passes config=MERGECFG, whose rules file points at this repo, so the merge tool loads for any copy of the guard.

PCSL_RULE = "pr-create-session-link"
PCSL_CREATE = "mcp__github__create_pull_request"
PCSL_UPDATE = "mcp__github__update_pull_request"
PCSL_LINK = "https://claude.ai/code/"
PCSL_LINE = "Session: " + PCSL_LINK              # where the refusal's line starts; the draft-pr refusal must not print it
PCSL_OWN = PCSL_LINE + "session_x"              # this session's line (env cse_x)
PCSL_OTHER = PCSL_LINE + "session_y"            # another session's line
PCSL_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_x"}
PCSL_LOCAL = {"CLAUDE_CODE_REMOTE_SESSION_ID": None, "CLAUDE_CODE_HOST_SESSION_ID": None}   # a session with no id at all
PCSL_TARGET_LACKS = ("create_pull_request", "gh pr create")  # the refusal names neither the tool nor the command it refuses
PCSL_FIELDS = {"owner": "y", "repo": "x", "title": "x", "head": "h", "base": "main"}
PCSL_REFUSED = dict(expected="deny", rule=PCSL_RULE, carries=PCSL_OWN, lacks=PCSL_TARGET_LACKS)
# A desktop session names itself by its plain local id, not a URL. The ids are fixed digits, never the runner's own.
PCSL_HOST_ID = "local_11111111-2222-3333-4444-555555555555"       # this session's CLAUDE_CODE_HOST_SESSION_ID
PCSL_HOST_OTHER_ID = "local_66666666-7777-8888-9999-aaaaaaaaaaaa"  # another desktop session's id
PCSL_HOST_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": None, "CLAUDE_CODE_HOST_SESSION_ID": PCSL_HOST_ID}
PCSL_HOST_LINE = "Session: " + PCSL_HOST_ID
PCSL_HOST_OTHER_LINE = "Session: " + PCSL_HOST_OTHER_ID
PCSL_HOST_REFUSED = dict(expected="deny", rule=PCSL_RULE, carries=PCSL_HOST_LINE,
                         lacks=PCSL_TARGET_LACKS + (PCSL_LINK + "local_",))  # the line is the plain id: the URL form is not printed


def pcsl_create(name, expected, rule=None, cwd=STAMPREPO, env=PCSL_ENV, carries=(), lacks=(), **fields):
    """One MCP create call on the case's own fields. Draft is true and the body is absent unless the case sets them."""
    values = dict(PCSL_FIELDS, draft=True)
    values.update(fields)
    add(name, expected, rule=rule, tool=PCSL_CREATE, cwd=cwd, env=env, config=MERGECFG,
        carries=carries, lacks=lacks, **values)


def _pcsl_scope():
    """The two fixtures hold what the case names: a merge block in one stamp and none in the other, each a git tree.
    The cases branch on this, so a fixture that drifted would pass or refuse for the wrong reason."""
    materialize(STAMPREPO)
    materialize(STAMPNOBLOCK)
    problems = []
    import re
    import own_session  # hooks/own_session.py, the one home of the local id shape; the guard test runs from hooks/, so it is on sys.path
    for host in (PCSL_HOST_ID, PCSL_HOST_OTHER_ID):
        if not re.fullmatch(own_session._LOCAL_ID, host):
            problems.append("%s is not a local id of the shape the rule reads" % host)
    for where, has_block in ((STAMPREPO, True), (STAMPNOBLOCK, False)):
        if not os.path.isdir(os.path.join(where, ".git")):
            problems.append("%s is not a git tree" % where)
        try:
            with open(os.path.join(where, ".github", "stamp.json"), encoding="utf-8") as handle:  # glossary-ok: the repo's own file name
                claim_config = json.load(handle)
        except (OSError, ValueError) as error:
            problems.append("%s has no readable stamp (%s)" % (where, error))
            continue
        if ("merge" in claim_config) != has_block:
            problems.append("%s has %s merge block" % (where, "no" if has_block else "a"))
    if problems:
        return False, "; ".join(problems)
    return True, "the merge repo holds a merge block, the plain repo holds none, both are git trees, and the local ids have the shape the rule reads"


# Refused: the body names no link of this session. The reason gives the line to add, and it names no tool or command.
pcsl_create("pr-create-session-link: a create with no body is refused", **PCSL_REFUSED)
pcsl_create("pr-create-session-link: a create with an empty body is refused", body="", **PCSL_REFUSED)
pcsl_create("pr-create-session-link: a create whose body is x is refused", body="x", **PCSL_REFUSED)
pcsl_create("pr-create-session-link: a create whose body holds another session's link only is refused", body=PCSL_OTHER,
            **PCSL_REFUSED)
# A non-string body reads as a body with no link. The carried line is what separates a refusal from a crash that allows.
pcsl_create("pr-create-session-link: a create whose body is not a string is refused, not crashed", body=5, **PCSL_REFUSED)

# The draft-pr refusal comes first: a draft false create gets it whatever its body holds. The link line must not be printed by it.
pcsl_create("pr-create-session-link: a draft false create with no body gets the draft-pr refusal first", expected="deny",
            rule="draft-pr", carries=("draft", "integration PR"), lacks=DRAFT_LACKS + (PCSL_LINE,), draft=False)
pcsl_create("pr-create-session-link: a draft false create with this session's link gets the draft-pr refusal first",
            expected="deny", rule="draft-pr", carries=("draft", "integration PR"), lacks=DRAFT_LACKS + (PCSL_LINE,),
            draft=False, body=PCSL_OWN)

# Allowed: the link is this session's, on its own line or in prose. Each control below changes one factor from the refused rows.
pcsl_create("pr-create-session-link: a body with this session's link on its own line is allowed", expected="allow",
            body="Summary of the change.\n\n" + PCSL_OWN + "\n")
pcsl_create("pr-create-session-link: a body that names this session's link inside prose is allowed", expected="allow",
            body="Opened from " + PCSL_LINK + "session_x, the session that wrote it.")
pcsl_create("pr-create-session-link: a create from a local session with no session id is allowed", expected="allow",
            env=PCSL_LOCAL)
pcsl_create("pr-create-session-link: a create in a repo with no merge tool is refused", cwd=STAMPNOBLOCK, **PCSL_REFUSED)
add("pr-create-session-link: an MCP update of a pull request is allowed, the rule judges only a create", "allow",
    tool=PCSL_UPDATE, cwd=STAMPREPO, env=PCSL_ENV, config=MERGECFG, owner="y", repo="x", pullNumber=12,
    body="Updated the description only.")

# A desktop session with no cloud id is judged by its plain local line, in any repo. The refusals come first.
pcsl_create("pr-create-session-link: a local create with no body is refused", env=PCSL_HOST_ENV, **PCSL_HOST_REFUSED)
pcsl_create("pr-create-session-link: a local create whose body holds another local id's line is refused", env=PCSL_HOST_ENV,
            body="Summary.\n\n" + PCSL_HOST_OTHER_LINE + "\n", **PCSL_HOST_REFUSED)
pcsl_create("pr-create-session-link: a local create in a repo with no merge tool is refused", env=PCSL_HOST_ENV,
            cwd=STAMPNOBLOCK, **PCSL_HOST_REFUSED)
pcsl_create("pr-create-session-link: a local create whose body holds its own line is allowed", expected="allow", env=PCSL_HOST_ENV,
            body="Summary of the change.\n\n" + PCSL_HOST_LINE + "\n")
# Both ids set: the cloud id is this session's id, so the local line does not satisfy the rule, and the refusal names the cloud line only.
pcsl_create("pr-create-session-link: a local create under a cloud id needs the cloud line, not the local one",
            env={"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_x", "CLAUDE_CODE_HOST_SESSION_ID": PCSL_HOST_ID}, body=PCSL_HOST_LINE,
            expected="deny", rule=PCSL_RULE, carries=PCSL_OWN, lacks=PCSL_TARGET_LACKS + (PCSL_HOST_ID,))


# A `gh pr create` in a desktop session is judged by the same line, and so is one in a cloud session (the rows after the local
# ones). The body is read from -b, --body, -F, --body-file and a heredoc. A body the guard cannot read
# (--fill, --web, --template, a stdin pipe) counts as no line, even when the line is in the command, the pipe or the template file.
PCSL_BASH_LACKS = PCSL_TARGET_LACKS + ("https://claude.ai/code/local_", "--fill", "--web", "--template", "--body", "--body-file", "--draft")
PCSL_BODY_DIR = os.path.join(ROOT, "pcsl_body").replace("\\", "/")  # body files the Bash cases name by absolute path; a lazy fixture, one home; forward slashes, because the guard splits the command as a POSIX shell, which drops a Windows path's backslashes


def _build_pcsl_body():
    os.makedirs(PCSL_BODY_DIR, exist_ok=True)
    write(os.path.join(PCSL_BODY_DIR, "body.md"), "Summary of the change.\n\n" + PCSL_HOST_LINE + "\n")       # read by -F and --body-file
    write(os.path.join(PCSL_BODY_DIR, "template.md"), "Summary of the change.\n\n" + PCSL_HOST_LINE + "\n")   # named by --template, never read


lazy_fixture([PCSL_BODY_DIR], _build_pcsl_body)
PCSL_BASH = "gh pr create --draft --title t "

# Refused: no readable line from this session. The reason names the plain id line and no tool, command or flag.
sh("pr-create-session-link: a local gh pr create whose body holds no line is refused", PCSL_BASH + "-b 'Summary of the change.'",
   "deny", rule=PCSL_RULE, cwd=STAMPREPO, env=PCSL_HOST_ENV, carries=PCSL_HOST_LINE, lacks=PCSL_BASH_LACKS)
sh("pr-create-session-link: a local gh pr create in a repo with no merge tool is refused", PCSL_BASH + "-b 'Summary of the change.'",
   "deny", rule=PCSL_RULE, cwd=STAMPNOBLOCK, env=PCSL_HOST_ENV, carries=PCSL_HOST_LINE, lacks=PCSL_BASH_LACKS)
sh("pr-create-session-link: a local gh pr create whose body holds another local id's line is refused",
   PCSL_BASH + "-b '" + PCSL_HOST_OTHER_LINE + "'", "deny", rule=PCSL_RULE, cwd=STAMPREPO, env=PCSL_HOST_ENV,
   carries=PCSL_HOST_LINE, lacks=PCSL_BASH_LACKS)
sh("pr-create-session-link: a local gh pr create with --fill is refused, its body is not read",
   PCSL_BASH + "--fill", "deny", rule=PCSL_RULE, cwd=STAMPREPO, env=PCSL_HOST_ENV, carries=PCSL_HOST_LINE, lacks=PCSL_BASH_LACKS)
sh("pr-create-session-link: a local gh pr create with --web is refused, its body is not read",
   PCSL_BASH + "--web", "deny", rule=PCSL_RULE, cwd=STAMPREPO, env=PCSL_HOST_ENV, carries=PCSL_HOST_LINE, lacks=PCSL_BASH_LACKS)
sh("pr-create-session-link: a local gh pr create with --template is refused, its template file is not read",
   PCSL_BASH + "--template " + PCSL_BODY_DIR + "/template.md", "deny", rule=PCSL_RULE, cwd=STAMPREPO, env=PCSL_HOST_ENV,
   carries=PCSL_HOST_LINE, lacks=PCSL_BASH_LACKS)
sh("pr-create-session-link: a local gh pr create whose stdin pipe holds the line is refused, the pipe is not read",
   "echo '" + PCSL_HOST_LINE + "' | " + PCSL_BASH + "-F -", "deny", rule=PCSL_RULE, cwd=STAMPREPO, env=PCSL_HOST_ENV,
   carries=PCSL_HOST_LINE, lacks=PCSL_BASH_LACKS)

# Allowed: the line is read from each body source a session uses. Each control changes one factor from the refused rows.
sh("pr-create-session-link: a local gh pr create with its line in -b is allowed", PCSL_BASH + "-b '" + PCSL_HOST_LINE + "'",
   "allow", cwd=STAMPREPO, env=PCSL_HOST_ENV)
sh("pr-create-session-link: a local gh pr create with its line in --body is allowed", PCSL_BASH + "--body '" + PCSL_HOST_LINE + "'",
   "allow", cwd=STAMPREPO, env=PCSL_HOST_ENV)
sh("pr-create-session-link: a local gh pr create with its line in a heredoc on stdin is allowed",
   PCSL_BASH + "-F - <<'EOF'\nSummary of the change.\n\n" + PCSL_HOST_LINE + "\nEOF", "allow", cwd=STAMPREPO, env=PCSL_HOST_ENV)
sh("pr-create-session-link: a local gh pr create with its line in a -F file is allowed", PCSL_BASH + "-F " + PCSL_BODY_DIR + "/body.md",
   "allow", cwd=STAMPREPO, env=PCSL_HOST_ENV)
sh("pr-create-session-link: a local gh pr create with its line in a --body-file is allowed",
   PCSL_BASH + "--body-file " + PCSL_BODY_DIR + "/body.md", "allow", cwd=STAMPREPO, env=PCSL_HOST_ENV)
sh("pr-create-session-link: a gh pr create from a session with no id at all is allowed", PCSL_BASH + "-b 'Summary of the change.'",
   "allow", cwd=STAMPREPO, env=PCSL_LOCAL)
# A cloud session's `gh pr create` names the session by its cloud line, as its MCP create does (owner, 23:12 and 23:22 CST
# Dec 23, 2026: a cloud session writes with gh as a computer does).
PCSL_CLOUD = dict(PCSL_ENV, CLAUDE_CODE_REMOTE="true")
sh("pr-create-session-link: a cloud gh pr create with this session's line is allowed", PCSL_BASH + "-b '" + PCSL_OWN + "'",
   "allow", cwd=STAMPREPO, env=PCSL_CLOUD)
sh("pr-create-session-link: a cloud gh pr create whose body holds no line is refused", PCSL_BASH + "-b 'Summary of the change.'",
   "deny", rule=PCSL_RULE, cwd=STAMPREPO, env=PCSL_CLOUD, carries=PCSL_OWN, lacks=PCSL_BASH_LACKS)


def pcsl_override_check():
    """The owner types `override` after a refused create: the next create passes once, then the create after it is refused again.
    The steps run through ov_story, the one home of the one-act story (section 36421)."""
    materialize(STAMPREPO)
    session = "pcsl-override"
    notes = []

    def create(seconds):
        return ov_call(PCSL_CREATE, dict(PCSL_FIELDS, draft=True), STAMPREPO, MERGECFG, session, seconds, env=PCSL_ENV)

    def typed_then_create(seconds):
        notes.append(ov_type(MERGECFG, session, "override", seconds - 1))
        return create(seconds)

    ok, why = ov_story([
        ("with no override", lambda: create(0), "deny", PCSL_RULE),
        ("the first create after the owner's override", lambda: typed_then_create(60), "allow", PCSL_RULE),
        ("the create after the one act", lambda: create(120), "deny", PCSL_RULE),
    ])
    note = "; ".join(text for text in notes if text)
    if not ok:
        return False, why + (("; " + note) if note else "")
    return True, "refused with no override, allowed once after the owner's override, then refused again"


# This section loads after the join of LOG_CHECKS_EXTRA (section 40805), so its log checks join LOG_CHECKS directly, as section 40806 does.
PCSL_SCOPE_LABEL = "pr-create-session-link: the merge repo and the plain repo hold the stamps their cases name, and the local ids have the rule's shape"
PCSL_OVERRIDE_LABEL = "pr-create-session-link: a one-act override lifts a refused create once, then the next create is refused again"
LOG_FAMILY[PCSL_SCOPE_LABEL] = FAMILY
LOG_FAMILY[PCSL_OVERRIDE_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((PCSL_SCOPE_LABEL, _pcsl_scope), (PCSL_OVERRIDE_LABEL, pcsl_override_check))
