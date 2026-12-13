# section 29666
FAMILY = "rule9"  # the family the cases below had before this section

# ---- Lane effort pin. A lane session runs Sonnet at high effort. A create_session that tags a lane
# names that effort in its `effort` field, and its prompt opens with the owner's grant: the first
# non-blank line is `Grant: <owner words>, <time>`, and the brief follows it. A prompt that is only
# the effort command is refused. Calls without the lane tag are not judged by this rule.
LANE_TOOL = "mcp__claude-code-remote__create_session"
# A lane start also names its repo in `source_url` (rule lane-start-settings). Each lane case names its checkout by
# `cwd` and carries a source_url of that repo, so this rule judges only the effort pin.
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
LANE_EFFORT_FIELD = "high"
# A lane start's title opens with `Lane <branch slug>:` (rule lane-title-slug). Every lane start case carries it, so a
# case that expects another rule names only its own cause.
LANE_TITLE = "Lane lane-title-slug: do-the-task-in-the-brief-file"
# A start whose brief is judged by its Topic: the title's topic is the one the brief must name (rule lane-one-topic).
LANE_TITLE_ALPHA = "Lane lane-title-slug: alpha"


def _build_origins(origins):
    """Real checkouts, each with the origin `origins` names. A case names one by `cwd`."""
    for where, url in origins.items():
        make_repo(where, {"README.md": "# r\n"})
        added = run_vcs(where, "remote", "add", "origin", url)
        if added.returncode != 0:
            sys.exit("fixture setup failed in build_fixtures: `remote add origin` failed in %r. stderr: %s"
                     % (where, added.stderr.strip()))


def _build_lane_origins():
    """Three real checkouts, each with the origin LANE_ORIGINS names. A lane case names one by `cwd`."""
    _build_origins(LANE_ORIGINS)


lazy_fixture(list(LANE_ORIGINS), _build_lane_origins)
add("lane-effort-pin: lane tag with the effort command padded by space and a newline is denied",
    "deny", "lane-effort-pin", tool=LANE_TOOL, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="  /effort high\n")
add("lane-effort-pin: lane tag with the effort command and a trailing newline is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="/effort high\n")
add("lane-effort-pin: lane tag with a grant line first and effort high is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with blank lines before the grant line is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="\n  \n" + LANE_PROMPT,
    effort=LANE_EFFORT_FIELD, model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with the effort command alone is denied, even at effort high", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="/effort high",
    effort=LANE_EFFORT_FIELD, model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with a grant line that is not first is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS,
    prompt="Do the task in the brief file.\n" + LANE_GRANT, effort=LANE_EFFORT_FIELD,
    carries="Grant", model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with a brief after the effort command is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="/effort high\nbrief",
    effort=LANE_EFFORT_FIELD, carries="Grant")
add("lane-effort-pin: lane tag with a prompt that is not the effort command is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="do the task")
add("lane-effort-pin: lane tag with /effort medium is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="/effort medium")
add("lane-effort-pin: lane tag with no prompt is denied", "deny", "lane-effort-pin",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS)
# The refusal of a missing or other effort names the field, and never the old two-step start (the effort
# command, then the brief by send_message), which the owner disowned.
add("lane-effort-pin: lane tag with no effort field is denied, even with the grant line first", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt=LANE_PROMPT,
    lacks="send_message", model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with effort medium is denied, even with the grant line first", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt=LANE_PROMPT,
    effort="medium", lacks="send_message", model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with the effort command padded by space and a newline, and no grant, is denied",
    "deny", "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="  /effort high\n",
    effort=LANE_EFFORT_FIELD, carries="Grant")
add("lane-effort-pin: lane tag with the effort command and a trailing newline, and no grant, is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS, prompt="/effort high\n",
    effort=LANE_EFFORT_FIELD, carries="Grant")
add("lane-effort-pin: lane tag with a trailing space and a wrong prompt is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO,
    tags=["cs-build:lane ", "cs-repo:swlshiv/claude-settings"], prompt="do the task")
add("lane-effort-pin: upper-case lane tag with a wrong prompt is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, cwd=LANE_REPO,
    tags=["CS-BUILD:LANE", "cs-repo:swlshiv/claude-settings"], prompt="do the task")
add("lane-effort-pin: lane tag given as a string with a wrong prompt is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags="cs-build:lane", prompt="do the task")
# Tags are retired: a create_session is a lane start unless its prompt opens with the standing marker, so a standing start
# is judged by no lane rule, whatever its prompt says after the marker.
add("lane-effort-pin: a standing start with any prompt is allowed", "allow",
    tool=LANE_TOOL, prompt=STANDING_START_PROMPT)
# The marker line names its hat and the effort command follows on the next line. A marker with no hat word is a lane start.
add("lane-effort-pin: a standing start whose prompt is the effort command alone is allowed", "allow",
    tool=LANE_TOOL, prompt=STANDING_BRIEF + " triage\n/effort high")
add("lane-effort-pin: a create_session with no tags and no marker is judged: a prompt with no Grant line is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt="do the task", effort=LANE_EFFORT_FIELD)
# Grant start. The owner ruled ("B is good"): a lane starts with the effort field at
# high and its whole brief as the prompt, opening with the Grant line. The brief's Topic must match the topic in the
# start's title, `Lane <slug>: <topic>` (rule lane-one-topic). Tags are retired, so no tag is read. A Grant line with no
# owner words is no grant: a template placeholder, or punctuation alone, is refused.
add("lane-one-topic: a start titled for topic alpha with a brief for topic colors is denied", "deny",
    "lane-one-topic", tool=LANE_TOOL, title=LANE_TITLE_ALPHA, cwd=LANE_REPO,
    prompt=LANE_GRANT + "\nLane brief: icon-a. Topic: colors.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-one-topic: a start titled for topic alpha with a brief for topic alpha is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE_ALPHA, cwd=LANE_REPO,
    prompt=LANE_GRANT + "\nLane brief: icon-a. Topic: alpha.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
# A start's brief marker must sit on the first line after the Grant line. A marker past a preamble line is read by
# no one, so this start names topic colors on a start of topic alpha and passes. The marker-first starts above are
# its controls: topic alpha is allowed and topic colors is denied.
add("lane-one-topic: a start titled for topic alpha with a marker past a preamble line, for topic colors, is denied",
    "deny", "lane-one-topic", tool=LANE_TOOL, title=LANE_TITLE_ALPHA, cwd=LANE_REPO,
    prompt=LANE_GRANT + "\nRead the brief file first.\nLane brief: icon-a. Topic: colors.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with a grant line that holds a template placeholder is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS,
    prompt="Grant: <owner words>, <time>\nDo the task in the brief file.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-effort-pin: lane tag with a grant line that is only a comma is denied", "deny",
    "lane-effort-pin", tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, tags=OWN_LANE_TAGS,
    prompt="Grant: ,\nDo the task in the brief file.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
# A start whose title holds no topic gives its brief's Topic nothing to match. Its refusal names the title, not a tag.
# It must not steer to create_session, because this call is the start.
add("lane-one-topic: a create_session start whose title is no lane title is denied, and its reason names the title",
    "deny", "lane-one-topic", tool=LANE_TOOL, title="a lane session", cwd=LANE_REPO,
    prompt=LANE_GRANT + "\nLane brief: icon-a. Topic: alpha.", effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL,
    carries=(("the lane's title is not",),), lacks="start one with create_session")

# ---- Lane repo. A lane start names the repo it works in: its `source_url` must name the calling checkout's origin repo, the
# owner and name of the origin's path with `.git` stripped. The host is never read, so the proxy's URL names the same repo.
# Tags are retired: the rule that read a `cs-repo` tag (lane-repo-tag) is folded into lane-start-settings. A start whose
# source_url names another repo is refused under lane-start-settings, so a roll-out lane needs the owner's override. Each
# case names its checkout by `cwd`, never the runner's own checkout. Each origin pairs an allow with a deny for another repo,
# so a rule that accepts every source_url, or reads the host, turns a case red.
LANE_OTHER_SOURCE = "https://github.com/shivinate7/q_max"  # a repo that is not the checkout's
LANE_REPO_RULE = "lane-start-settings"
add("lane-start-settings: source_url of the checkout's own repo is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: source_url of another repo is denied, and the reason names the checkout's repo", "deny",
    LANE_REPO_RULE, tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_OTHER_SOURCE, carries=("source_url", "swlshiv/claude-settings"))
add("lane-start-settings: source_url of the checkout's own repo with a space either side is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=" " + LANE_SOURCE_URL + " ")
add("lane-start-settings: source_url in its short form is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url="claude-settings")
add("lane-start-settings: source_url in other case is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url="https://github.com/Swlshiv/Claude-Settings")
add("lane-start-settings: a roll-out lane whose source_url is another repo is denied", "deny",
    LANE_REPO_RULE, tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_OTHER_SOURCE)
add("lane-start-settings: a proxy-host origin, its own source_url is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_PROXY, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: a proxy-host origin, another repo's source_url is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_PROXY, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_OTHER_SOURCE)
add("lane-start-settings: an origin with a .git suffix, its own source_url is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_GIT, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: an origin with a .git suffix, another repo's source_url is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_GIT, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_OTHER_SOURCE)

# No readable origin: a git checkout with no origin remote, and a folder that is no checkout at all (NOGIT).
# With no origin to compare to, a full GitHub URL as source_url passes; the short form is denied. Three cases
# per checkout: the full URL, the short form, and a source_url that is another repo's full URL.
LANE_NO_ORIGIN = os.path.join(ROOT, "lanenoorigin")  # a git checkout with no origin remote


def _build_lane_no_origin():
    """A real checkout that holds no `origin` remote. A lane case names it by `cwd`."""
    make_repo(LANE_NO_ORIGIN, {"README.md": "# r\n"})


lazy_fixture([LANE_NO_ORIGIN], _build_lane_no_origin)
add("lane-start-settings: a checkout with no origin, a full GitHub source_url is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_NO_ORIGIN, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: a checkout with no origin, a short source_url is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_NO_ORIGIN, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url="claude-settings")
# Decided (a refuter was consulted): a checkout where no repo can be read has no origin to name, so the repo check
# passes any GitHub source_url. This case was denied before.
add("lane-start-settings: a checkout with no origin, another repo's full source_url is allowed, as no repo can be read", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_NO_ORIGIN, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_OTHER_SOURCE)
add("lane-start-settings: a folder that is not a checkout, a full GitHub source_url is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=NOGIT, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: a folder that is not a checkout, a short source_url is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=NOGIT, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url="swlshiv/claude-settings")

# A local-path origin, with no scheme, names its repo by the path itself. Its own source_url passes; another's does not.
add("lane-start-settings: a local-path origin, its own source_url is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_LOCAL, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: a local-path origin, another repo's source_url is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_LOCAL, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_OTHER_SOURCE)

# The origin forms that the parse arms read. Each pins its arm with the raw origin: see RAW_ORIGIN_ENV.
add("lane-start-settings: an scp origin, its own source_url is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_SCP, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD, env=RAW_ORIGIN_ENV,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: an scp origin, another repo's source_url is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_SCP, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD, env=RAW_ORIGIN_ENV,
    model="sonnet", source_url=LANE_OTHER_SOURCE)
add("lane-start-settings: an ssh origin with a port, its own source_url is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_SSH, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD, env=RAW_ORIGIN_ENV,
    model="sonnet", source_url=LANE_SOURCE_URL)
add("lane-start-settings: an ssh origin with a port, another repo's source_url is denied", "deny", LANE_REPO_RULE,
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_SSH, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD, env=RAW_ORIGIN_ENV,
    model="sonnet", source_url=LANE_OTHER_SOURCE)

# An extras file names the GitHub repo: the roadmap reads its "roadmap" object's "github" first (skills/roadmap/build.py
# extras() and github_slug()), so that name wins over the origin's path. The origin here is not a GitHub URL.
LANE_EXTRAS = os.path.join(ROOT, "laneextras")  # a non-GitHub origin, and an extras file that names org/name


def _build_lane_extras():
    """A real checkout whose extras file names org/name, with a non-GitHub origin. A lane case names it by `cwd`."""
    make_repo(LANE_EXTRAS, {"README.md": "# r\n",
                            ".claude/layout-extras.json": json.dumps({"roadmap": {"github": "org/name"}}) + "\n"})
    added = run_vcs(LANE_EXTRAS, "remote", "add", "origin", "https://git.example.com/x/y")
    if added.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: `remote add origin` failed in %r. stderr: %s"
                 % (LANE_EXTRAS, added.stderr.strip()))


lazy_fixture([LANE_EXTRAS], _build_lane_extras)
add("lane-start-settings: an extras file names the GitHub repo, a source_url naming it is allowed", "allow",
    tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_EXTRAS, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url="https://github.com/org/name")
add("lane-start-settings: an extras file names the GitHub repo, the origin's own source_url is denied", "deny",
    LANE_REPO_RULE, tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_EXTRAS, prompt=LANE_PROMPT, effort=LANE_EFFORT_FIELD,
    model="sonnet", source_url=LANE_SOURCE_URL, carries=("source_url", "org/name"))


# =========================================================================== 5h. the merge target's checkout
#
# Rule merge-confirm-repo (REPO_RULE). A cloud session's `merge <pr> --confirm` runs in the checkout the command names: the value of
# -C or --repo-dir (either spelling, glued or not, anywhere in the command, the last one wins), else the `cd X &&` directory, else the
# working directory. The guard reads that checkout's repo and allows the merge only when a tag of the own newest get_session record
# names the same cs-repo repo. A flag value that cannot be read, and a record that cannot be read, are denied. Outside the cloud, and
# --lane-lint (which merges no pull request), are not judged.
