# section 29666
FAMILY = "rule9"  # the family the cases below had before this section

# ---- Lane effort pin. A lane runs Sonnet at medium effort. A create_session that tags a lane
# names that effort in its `effort` field, and its prompt opens with the owner's grant: the first
# non-blank line is `Grant: <owner words>, <time>`, and the brief follows it. A prompt that is only
# the effort command is refused. Calls without the lane tag are not judged by this rule.
LANE_TOOL = "mcp__claude-code-remote__create_session"
# Each lane case names its checkout by `cwd`, never the runner's own checkout.
LANE_REPO = os.path.join(ROOT, "lanerepo")      # a checkout whose origin is claude-settings on GitHub
LANE_PROXY = os.path.join(ROOT, "laneproxy")    # the same repo, its origin behind the agent proxy's host
LANE_GIT = os.path.join(ROOT, "lanegit")        # the same repo, its origin with a `.git` suffix
LANE_LOCAL = os.path.join(ROOT, "lanelocal")    # the same repo, its origin a local path with no scheme
LANE_SCP = os.path.join(ROOT, "lanescp")        # the same repo, its origin in scp form
LANE_SSH = os.path.join(ROOT, "lanessh")        # the same repo, its origin an ssh URL with a port
LANE_ORIGINS = {
    LANE_REPO: "https://github.com/swlshiv/claude-settings",
    LANE_PROXY: "http://local_proxy@127.0.0.1:1234/git/swlshiv/claude-settings",
    LANE_GIT: "https://github.com/swlshiv/claude-settings.git",
    LANE_LOCAL: "/srv/repos/swlshiv/claude-settings.git",
    LANE_SCP: "git@github.com:swlshiv/claude-settings.git",
    LANE_SSH: "ssh://git@github.com:22/swlshiv/claude-settings",
}
# The container's global git config rewrites an scp origin to https, through GIT_CONFIG_* in the environment.
# A case that pins the scp parse arm clears those variables for its own guard run, so the raw origin is read.
RAW_ORIGIN_ENV = {name: None for name in os.environ if name.startswith("GIT_CONFIG_")}
OWN_LANE_TAGS = ["cs-build:lane", "cs-repo:swlshiv/claude-settings"]
# A lane call names the model it starts on and the repo it starts from. Each allow case below carries both.
LANE_SOURCE_URL = "https://github.com/swlshiv/claude-settings"
# The lane start's prompt: the owner's grant as its first non-blank line, then the brief. The lane's effort is
# the `effort` field. Every lane case below carries both, so a case that expects another rule names only its own cause.
LANE_GRANT = "Grant: B is good, 13:19 CST Nov 10"
LANE_PROMPT = LANE_GRANT + "\nDo the task in the brief file."
LANE_EFFORT_FIELD = "medium"
# A title is a free label that no rule judges (decision agent-model-cap, The lane title). Every lane start case carries one.
LANE_TITLE = "do the task in the brief file"
# The open pull requests of the lane's cs-repo, for lane-step-dup-pr: a stand-in for claude-settings with none open. A start
# that names a brief step reads them, and with no stand-in that read fails on a machine with no gh (as CI's), so the start is
# refused. Defined here, ahead of the cases that use it, so one home serves s29666, s30130 and s43500.
LANE_START_GH = os.path.join(ROOT, "lanestart-gh")
# The PATH of a lane start that names a brief step: the stand-in pull request tool, then git's folder. The step's lease is
# read with git on the checkout's origin, which _build_lane_origins points at a local bare, so no read leaves this machine.
LANE_START_PATH = fake_gh_path(LANE_START_GH) + os.pathsep + GIT_PATH

# A lane start is known by its Lane brief line, never by its tags. lane_start_prompt puts the line where the guard reads
# it, the first line after any Grant line; lane_add is add() for a lane start, with a transcript that proves the step free.
LANE_BRIEF = "Lane brief: lane-task. Topic: lane-topic."
# The stand-in for o/r with no open pull request, for a start whose source_url names that repo.
STEPDUP_NO_OPEN_PR_R9 = fake_gh_path(ARCHCLOSED) + os.pathsep + GIT_PATH


def lane_start_prompt(body=""):
    first, _, rest = body.lstrip().partition("\n")
    if first.startswith("Grant:"):
        return first + "\n" + LANE_BRIEF + ("\n" + rest if rest else "")
    return LANE_BRIEF + ("\n" + body if body else "")


def lane_add(name, expected, rule=None, **kw):
    kw["prompt"] = lane_start_prompt(kw.get("prompt", ""))
    kw.setdefault("transcript", role_path("lane-start-listed"))
    kw.setdefault("env_path", LANE_START_PATH)
    add(name, expected, rule, **kw)

# The local bare that LANE_REPO's origin rewrites to. Its path ends in swlshiv/claude-settings.git, the shape a local origin
# parses to for the repo tag, because `git remote get-url` expands the rewrite.
LANE_LEASE_BARE = os.path.join(ROOT, "lane-lease", "swlshiv", "claude-settings.git")


def build_lane_start_gh():
    """The stand-in pull request tool for claude-settings: it answers only that repo, and holds no open pull request."""
    make_fake_gh(LANE_START_GH, "main", need=[ARCH_REPO_SETTINGS])


lazy_fixture([LANE_START_GH], build_lane_start_gh)


def _build_origins(origins, heads=None):
    """Real checkouts, each with the origin `origins` names. A case names one by `cwd`. `heads` names the branch each
    checkout is moved to (`git checkout -B`), or DETACHED_HEAD; each one is read back with git, and a checkout on another
    head stops the run, so a case never passes on a checkout it did not build."""
    for where, url in origins.items():
        make_repo(where, {"README.md": "# r\n"})
        added = run_vcs(where, "remote", "add", "origin", url)
        if added.returncode != 0:
            sys.exit("fixture setup failed in build_fixtures: `remote add origin` failed in %r. stderr: %s"
                     % (where, added.stderr.strip()))
        head = (heads or {}).get(where)
        if head is None:
            continue
        if head == DETACHED_HEAD:
            moved = run_vcs(where, "checkout", "-q", "--detach")
        else:
            moved = run_vcs(where, "checkout", "-q", "-B", head)
        if moved.returncode != 0:
            sys.exit("fixture setup failed in _build_origins: checkout of %r failed in %r. stderr: %s"
                     % (head, where, moved.stderr.strip()))
        named = run_vcs(where, "symbolic-ref", "-q", "--short", "HEAD")
        now = named.stdout.strip() if named.returncode == 0 else DETACHED_HEAD
        if now != head:
            sys.exit("fixture setup failed in _build_origins: %r is on %r, want %r" % (where, now, head))


def _build_lane_origins():
    """Three real checkouts, each with the origin LANE_ORIGINS names. A lane case names one by `cwd`. LANE_REPO's own
    origin is the real GitHub URL; an insteadOf rewrite in its config sends git's reads of it to the empty local bare."""
    _build_origins(LANE_ORIGINS)
    os.makedirs(LANE_LEASE_BARE, exist_ok=True)
    init = run_vcs(LANE_LEASE_BARE, "init", "-q", "--bare")
    rewrite = run_vcs(LANE_REPO, "config", "url.%s.insteadOf" % LANE_LEASE_BARE, LANE_ORIGINS[LANE_REPO])
    if init.returncode or rewrite.returncode:
        sys.exit("fixture setup failed in _build_lane_origins: the lease bare or its insteadOf rewrite did not build (%s)"
                 % (init.stderr.strip() or rewrite.stderr.strip()))


lazy_fixture(list(LANE_ORIGINS), _build_lane_origins)
lane_add("lane-effort-pin: lane tag with the effort command padded by space and a newline is denied",
    "deny", "lane-effort-pin", tool=LANE_TOOL, cwd=LANE_REPO, prompt="  /effort high\n")
lane_add("lane-effort-pin: lane tag with the effort command and a trailing newline is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, cwd=LANE_REPO, prompt="/effort high\n")
lane_add("lane-effort-pin: lane tag with a grant line first and effort medium is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
lane_add("lane-effort-pin: lane tag with blank lines before the grant line is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="\n  \n" + LANE_PROMPT,
    effort=LANE_EFFORT_FIELD, model="sonnet", source_url=LANE_SOURCE_URL)
lane_add("lane-effort-pin: lane tag with the effort command alone is denied, even at effort medium", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="/effort high",
    effort=LANE_EFFORT_FIELD, model="sonnet", source_url=LANE_SOURCE_URL)
lane_add("lane-effort-pin: lane tag with a grant line that is not first is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO,
    prompt="Do the task in the brief file.\n" + LANE_GRANT, effort=LANE_EFFORT_FIELD,
    carries="Grant", model="sonnet", source_url=LANE_SOURCE_URL)
lane_add("lane-effort-pin: lane tag with a brief after the effort command is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="/effort high\nbrief",
    effort=LANE_EFFORT_FIELD, carries="Grant")
lane_add("lane-effort-pin: lane tag with a prompt that is not the effort command is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="do the task")
lane_add("lane-effort-pin: lane tag with /effort medium is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="/effort medium")
lane_add("lane-effort-pin: lane tag with no prompt is denied", "deny", "lane-effort-pin",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO)
# The refusal of a missing or other effort names the field, and never the old two-step start (the effort
# command, then the brief by send_message), which the owner disowned.
lane_add("lane-effort-pin: lane tag with no effort field is denied, even with the grant line first", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT,
    lacks="send_message", model="sonnet", source_url=LANE_SOURCE_URL)
lane_add("lane-effort-pin: lane tag with effort high is denied, even with the grant line first", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT,
    effort="high", lacks="send_message", model="sonnet", source_url=LANE_SOURCE_URL)
lane_add("lane-effort-pin: lane tag with the effort command padded by space and a newline, and no grant, is denied",
    "deny", "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="  /effort high\n",
    effort=LANE_EFFORT_FIELD, carries="Grant")
lane_add("lane-effort-pin: lane tag with the effort command and a trailing newline, and no grant, is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="/effort high\n",
    effort=LANE_EFFORT_FIELD, carries="Grant")
add("lane-effort-pin: triage tag with any prompt is allowed", "allow",
    tool=LANE_TOOL, tags=["cs-build:triage"], prompt="do the task")
add("lane-effort-pin: a create_session with no lane tag passes unchanged, with the effort command alone", "allow",
    tool=LANE_TOOL, tags=["cs-build:triage"], prompt="/effort high")
add("lane-effort-pin: create_session with no tags is allowed", "allow",
    tool=LANE_TOOL, prompt="do the task")
# Grant start. The owner ruled ("B is good"): a lane starts with the effort field at
# medium and its whole brief as the prompt, opening with the Grant line. The brief's Topic must match the lane's cs-topic tag
# at create_session, as it must at send_message (rule lane-one-topic). A Grant line with no owner words is no grant: a
# template placeholder, or punctuation alone, is refused.
# The marker must sit on the first line after the Grant line. Below a preamble line it still marks a lane start, and
# the start is refused: no reader would judge its step or topic. A plain add, so the prompt stays as written.
add("lane-one-topic: a start whose brief marker is past a preamble line is denied", "deny", "lane-one-topic",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO,
    prompt=LANE_GRANT + "\nRead the brief file first.\nLane brief: icon-a. Topic: colors.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL, transcript=role_path("lane-start-listed"), env_path=LANE_START_PATH,
    carries="not the first line after the Grant line")
# The Grant line also breaks lane-one-topic, which is judged first: the refusal lists lane-effort-pin after it.
lane_add("lane-effort-pin: lane tag with a grant line that holds a template placeholder is denied", "deny",
    "lane-one-topic", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO,
    prompt="Grant: <owner words>, <time>\nDo the task in the brief file.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL, carries="lane-effort-pin: ")
lane_add("lane-effort-pin: lane tag with a grant line that is only a comma is denied", "deny",
    "lane-one-topic", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO,
    prompt="Grant: ,\nDo the task in the brief file.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL, carries="lane-effort-pin: ")
# A brief line with no Topic names nothing to hold the lane to. The refusal must not steer to create_session, because
# this call is the start.
add("lane-one-topic: a start whose brief line names no Topic is denied", "deny", "lane-one-topic", tool=LANE_TOOL,
    title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_GRANT + "\nLane brief: icon-a.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL, transcript=role_path("lane-start-listed"), env_path=LANE_START_PATH,
    carries="Topic", lacks="start one with create_session")

# ---- The repo of a start is its source_url (decision agent-model-cap, the lane start). No rule compares it with the
# checkout: a start for another repo is a roll-out lane. A start whose URL names no readable repo cannot prove its step
# free, so lane-step-dup refuses it.
lane_add("lane start repo: a start whose source_url names another repo than the checkout's is allowed", "allow",
         tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD, model="sonnet",
         source_url="https://github.com/o/r", env_path=STEPDUP_NO_OPEN_PR_R9)
for _shape, _url in (("a short name", "claude-settings"), ("a non-GitHub URL", "https://gitlab.com/o/r"),
                     ("an empty string", "")):
    lane_add("lane start repo: a start whose source_url is " + _shape + " is refused", "deny",
             "lane-start-settings" if not _url else "lane-step-dup", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO,
             prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD, model="sonnet", source_url=_url)


# =========================================================================== 5h. the merge target's checkout
#
# Rule merge-confirm-repo (REPO_RULE). A cloud session's `merge <pr> --confirm` runs in the checkout the command names: the value of
# -C or --repo-dir (either spelling, glued or not, anywhere in the command, the last one wins), else the `cd X &&` directory, else the
# working directory. The guard reads that checkout's repo and allows the merge only when a tag of the own newest get_session record
# names the same cs-repo repo. A flag value that cannot be read, and a record that cannot be read, are denied. Outside the cloud, and
# --lane-lint (which merges no pull request), are not judged.
