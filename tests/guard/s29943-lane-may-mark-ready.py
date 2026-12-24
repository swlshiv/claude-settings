# section 29943
FAMILY = "lane-may-mark-ready"  # GUARD_FAMILY=lane-may-mark-ready selects this section's cases
#
# Decision draft-until-reviewed, ruling Q2: a lane marks its own lane PR ready once. The lane runs
# `merge --role lane --step <its step> <pr> --ready`. The guard lets that call through only when the
# checkout is on its step's branch (ruling own-998-b-lane-branch-proof: lane_head_refs, in either form, of an origin that is
# claude-settings), and the pull request's head is that step's branch, in either lane head form (shared_names.lane_head_refs).
# A cs-step tag of the own record proves nothing (ruling 992a, "a tag proves nothing").
#
# The bare `merge <pr> --ready` from a lane has no step, so it stays refused. s29942 pins that row.
# The cases that name LANE_BR_ON and LANE_BR_FORM run from a checkout on the step's branch (s13406 builds them). The case
# that runs from LANE_REPO, a checkout on main, is red on the guard before the change: its tagged record matches the step, so
# the old guard allows it. The other cases are controls, green on the old guard too.

LANE_READY_ROLE = MERGE_SHIM + " --role lane --step " + ARCHIVE_SLUG + " 12"  # pull request 12 is the fake gh's own number
LANE_READY_NOW = LANE_READY_ROLE + " --ready"
LANE_READY_CONFIRM = LANE_READY_ROLE + " --confirm"
LANE_READY_SHA = "d" * 40
LANE_READY_ENV = {**ROLE_ENV, "CLAUDE_CODE_REMOTE": "true"}  # the cloud env of s29942's CLOUD_ENV
LANE_READY_OWN = os.path.join(ROOT, "lane-ready-own")          # pull request 12's head is the lane's step
LANE_READY_FORM = os.path.join(ROOT, "lane-ready-form")        # its head is lane/<step>
LANE_READY_OTHER = os.path.join(ROOT, "lane-ready-other")      # its head is another step's branch
LANE_READY_PREFIX = os.path.join(ROOT, "lane-ready-prefix")    # its head is a prefix of the step's slug, not the slug
LANE_READY_BROKEN = os.path.join(ROOT, "lane-ready-broken")    # every gh call answers with a failure


def _build_lane_ready_gh():
    """The fake gh of each lane-ready case: a draft pull request 12 on claude-settings, with the head each folder names."""
    for folder, head in ((LANE_READY_OWN, ARCHIVE_SLUG), (LANE_READY_FORM, "lane/" + ARCHIVE_SLUG),
                         (LANE_READY_OTHER, "other-step"), (LANE_READY_PREFIX, "lane-closes")):
        make_fake_gh(folder, "main", need=[ARCH_REPO_SETTINGS], head_sha=LANE_READY_SHA, head_ref=head, draft=True)
    make_fake_gh(LANE_READY_BROKEN, "main", need=[ARCH_REPO_SETTINGS], head_sha=LANE_READY_SHA, head_ref=ARCHIVE_SLUG,
                 draft=True, broken=True)


lazy_fixture([LANE_READY_OWN, LANE_READY_FORM, LANE_READY_OTHER, LANE_READY_PREFIX, LANE_READY_BROKEN], _build_lane_ready_gh)


def lane_ready_path(folder):
    """The PATH a guard run gets to find the fake gh in `folder`, then the interpreter's and git's."""
    return folder + os.pathsep + PY_PATH + os.pathsep + GIT_PATH


# Case 1: the lane's own step, its checkout on the step's branch, and the head is the step's branch. Green on both guards.
sh("merge-role-proof: a lane marks its own lane PR ready with --role lane --step <its step> <pr> --ready is allowed",
   LANE_READY_NOW, "allow", silent=True, cwd=LANE_BR_ON, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)
# Case 1b: the same, with the head in the lane/<step> form, from a checkout on lane/<step>.
sh("merge-role-proof: a lane marks its lane PR ready when the head is lane/<its step>, the other form of its branch, is allowed",
   LANE_READY_NOW, "allow", silent=True, cwd=LANE_BR_FORM, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_FORM), config=LT_EMPTY)
# Case 1d: a `)` glued to the last word closes a subshell around the merge, and it is no part of the flag (_command_words), so the
# lane's own ready mark in a subshell reads as the same call and is allowed. A `--ready)` that kept its `)` would read as no ready flag.
sh("merge-role-proof: a lane marks its own lane PR ready inside a subshell is allowed",
   "(" + LANE_READY_NOW + ")", "allow", silent=True, cwd=LANE_BR_ON, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)
# Case 1c (red on the old guard): the tagged record names the step, the head is the step's branch, and the checkout is main. The
# tags prove the step on the old guard; the checkout must prove it, so the mark is refused from main. role_proof_hit refuses it first
# (6a, the checkout is not on the step's branch), so this case never reaches _lane_ready_own_pr. The head cases from the step's branch
# below do.
sh("merge-role-proof: a lane marks its lane PR ready from a checkout on main is refused, though its tagged record names the step",
   LANE_READY_NOW, "deny", rule=ROLE_RULE, cwd=LANE_REPO, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)

# Case 2 (control, green on the old guard): the same lane on a pull request whose head is not its step's branch is refused. From main,
# role_proof_hit refuses these before the head is read; the cases from the step's branch after them reach the head check.
sh("merge-role-proof: a lane marks a lane PR ready when its head is another step's branch is refused",
   LANE_READY_NOW, "deny", rule=ROLE_RULE, cwd=LANE_REPO, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_OTHER), config=LT_EMPTY)
sh("merge-role-proof: a lane marks a lane PR ready when its head is a prefix of its step's slug is refused",
   LANE_READY_NOW, "deny", rule=ROLE_RULE, cwd=LANE_REPO, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_PREFIX), config=LT_EMPTY)
# Case 2b (reaches _lane_ready_own_pr): the checkout is on the step's branch, so the role check and the repo check pass, and the pull
# request's head is another step's branch. lane_ready_hit refuses the head (rule merge-role-proof), not the checkout.
sh("merge-role-proof: a lane on its step's branch marks a lane PR ready whose head is another step's branch is refused by the head check",
   LANE_READY_NOW, "deny", rule=ROLE_RULE, cwd=LANE_BR_ON, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_OTHER), config=LT_EMPTY)
sh("merge-role-proof: a lane on its step's branch marks a lane PR ready whose head is a prefix of its step's slug is refused by the head check",
   LANE_READY_NOW, "deny", rule=ROLE_RULE, cwd=LANE_BR_ON, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_PREFIX), config=LT_EMPTY)
# A pull request read that cannot run is refused, whatever rule names it: the guard fails closed.
sh("merge-role-proof: a lane marks a lane PR ready when the pull request read fails is refused",
   LANE_READY_NOW, "deny", rule="merge-role-proof", cwd=LANE_REPO, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_BROKEN), config=LT_EMPTY)
# The step must prove itself: no --step is refused, and so is a --step the lane's record does not carry, even when the head is that branch.
sh("merge-role-proof: a lane marks a lane PR ready with no --step is refused",
   MERGE_SHIM + " --role lane 12 --ready", "deny", rule=ROLE_RULE, cwd=LANE_REPO, env=LANE_READY_ENV,
   transcript=role_path("lane-step"), env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)
sh("merge-role-proof: a lane marks a lane PR ready with a --step its record does not carry is refused, though the head is that branch",
   MERGE_SHIM + " --role lane --step other-step 12 --ready", "deny", rule=ROLE_RULE, cwd=LANE_REPO, env=LANE_READY_ENV,
   transcript=role_path("lane-step"), env_path=lane_ready_path(LANE_READY_OTHER), config=LT_EMPTY)

# Controls (green on the old guard): --confirm is judged as before, so the lane ready change does not widen it.
sh("merge-role-proof: a lane's --confirm of its own lane PR, in its own checkout on the step's branch, is allowed as before",
   LANE_READY_CONFIRM, "allow", silent=True, cwd=LANE_BR_ON, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)
# The role arm judges first (guard.py, step 6a, before the repo proof of 6a1), so a lane's role check refuses the call from a
# checkout that is not on its step's branch, and the rule that prints is merge-role-proof, not merge-confirm-repo.
sh("merge-role-proof: a lane's --confirm run from another repo's checkout is refused by the lane branch, before the repo proof",
   LANE_READY_CONFIRM, "deny", rule=ROLE_RULE, cwd=REPO_A, env=LANE_READY_ENV, transcript=role_path("lane-step"),
   env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)


# ---- slice 4: a session judges itself a lane by its branch or its own step lease, with no tag (decision session-tiers).
# The record below carries no tag at all (lane-untagged), so only the call's checkout can show a lane. The checkout is a lane's when it
# is on lane/<step> in claude-settings, when the session holds its step lease (step-<slug>) on a claude-settings origin, or when its lane
# role file's step names the branch. A lease of another repo's origin, another session's lease, a bare slug branch with no role file,
# and the removed batch hat's lease prove no lane. A lease read that fails refuses. The fixtures are built in s13410 (the SL_ names).
# A guard that reads the tags only allows each case that expects a deny.
SL_TX = role_path("lane-untagged")
SL_ROLE_FILE = lt_config("lane-role", {"merge-role.json": json.dumps({"session": ROLE_ENV["CLAUDE_CODE_REMOTE_SESSION_ID"], "role": "lane",
                                                                      "step": ARCHIVE_SLUG})}, sub="state")
SL_READY = MERGE_SHIM + " 12 --ready"


SL_NOGIT_PATH = ARCHCLOSED  # a folder with no git, so `git remote get-url` cannot start
SL_GIT_PATH = ARCHCLOSED + os.pathsep + GIT_PATH


def sl_mcp_ready(name, expected, cwd, transcript=SL_TX, env_path=None):
    """A draft-false update_pull_request from the checkout `cwd`. A deny names the lane rule."""
    add("merge-role-proof: " + name, expected, rule="merge-role-proof" if expected == "deny" else None, silent=expected == "allow",
        tool="mcp__github__update_pull_request", cwd=cwd, transcript=transcript, env=LANE_READY_ENV, config=LT_EMPTY, env_path=env_path,
        owner="o", repo="a", pullNumber=12, draft=False)


sl_mcp_ready("an untagged record on lane/<step> in claude-settings: an MCP ready mark is refused", "deny", SL_LANE_CS)
sl_mcp_ready("an untagged record holding its own step lease in claude-settings: an MCP ready mark is refused", "deny", SL_STEP_CS)
sl_mcp_ready("an untagged record whose step lease read fails in claude-settings: an MCP ready mark is refused", "deny", SL_STEP_BROKEN)
sl_mcp_ready("an untagged record holding the step lease in another repo: an MCP ready mark is allowed", "allow", SL_STEP_A)
sl_mcp_ready("an untagged record on lane/<step> in another repo: an MCP ready mark is allowed", "allow", SL_LANE_A)
sl_mcp_ready("an untagged record holding another session's step lease: an MCP ready mark is allowed", "allow", SL_STEP_OTHER)
sl_mcp_ready("a lane/<step> in claude-settings with only the old batch lease: an MCP ready mark is refused", "deny", SL_BATCH_LANE_CS)
sl_mcp_ready("an untagged record in a checkout whose origin git cannot name: an MCP ready mark is refused", "deny", SL_MAIN_CS,
             env_path=SL_NOGIT_PATH)
sl_mcp_ready("an untagged record in a checkout with no origin remote: an MCP ready mark is allowed", "allow", PUSHNOREMOTE,
             env_path=SL_GIT_PATH)
sl_mcp_ready("an untagged record on main with no lease: an MCP ready mark is allowed", "allow", SL_MAIN_CS)
sl_mcp_ready("an untagged record on the bare step slug with no role file: an MCP ready mark is allowed", "allow", SL_SLUG_CS)
sl_mcp_ready("a batch runner with its batch lease and no step lease: an MCP ready mark is allowed", "allow", SL_BATCH_CS)

# The merge tool's ready mark, judged by lane_ready_hit. A tag-only guard lets through a lane on lane/<step> with an untagged record, on a pull request whose head
# is another step's branch, because only the tags make it judge the lane. The control beside it has the head of its own step.
sh("merge-role-proof: an untagged record on lane/<its step> marks a PR ready whose head is another step's branch is refused by the head check",
   LANE_READY_NOW, "deny", rule=ROLE_RULE, cwd=LANE_BR_FORM, env=LANE_READY_ENV, transcript=SL_TX,
   env_path=lane_ready_path(LANE_READY_OTHER), config=LT_EMPTY)
sh("merge-role-proof: an untagged record on lane/<its step> marks its own PR ready is allowed",
   LANE_READY_NOW, "allow", silent=True, cwd=LANE_BR_FORM, env=LANE_READY_ENV, transcript=SL_TX,
   env_path=lane_ready_path(LANE_READY_FORM), config=LT_EMPTY)
# A tag-only guard lets this through: the lane role file's step names the bare-slug branch the checkout is on, and the call names no step, so it is no ready mark of
# its own pull request. Rule 3 reads the step from the role file, never from the branch name.
sh("merge-role-proof: an untagged record whose role file step is the checkout's branch marks a PR ready with no --step is refused",
   SL_READY, "deny", rule=ROLE_RULE, cwd=LANE_BR_ON, env=LANE_READY_ENV, transcript=SL_TX,
   env_path=lane_ready_path(LANE_READY_OWN), config=SL_ROLE_FILE)
# Control: a standing session (its coordinator lease, no step lease, no role file) marks ready from a claude-settings checkout.
sh("merge-role-proof: a standing session holding its coordinator lease in claude-settings marks a PR ready is allowed",
   SL_READY, "allow", silent=True, cwd=SL_STAND_CS, env=LANE_READY_ENV, transcript=SL_TX,
   env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)
sh("merge-role-proof: a lane/<step> in claude-settings with only the old batch lease marks a PR ready is refused",
   SL_READY, "deny", rule="merge-confirm-repo", cwd=SL_BATCH_LANE_CS, env=LANE_READY_ENV, transcript=SL_TX,
   env_path=lane_ready_path(LANE_READY_OWN), config=LT_EMPTY)

# The ready mark reads a heredoc body as the role flag does (s13406, "quoted heredoc"): data to a python reader, run by a shell.
QH_READY_PY = 'python3 - <<\'E\'\ns = "run `' + SL_READY + '` by hand"\nE'
sh("merge-role-proof: quoted heredoc: a lane's python script text that quotes the ready mark in backticks is data",
   QH_READY_PY, "allow", silent=True, cwd=LANE_BR_FORM, env=LANE_READY_ENV, transcript=SL_TX,
   env_path=lane_ready_path(LANE_READY_FORM), config=LT_EMPTY)
sh("merge-role-proof: quoted heredoc: a lane's bash body that holds a bare ready mark is refused",
   "bash <<'E'\necho `" + SL_READY + "`\nE", "deny", rule=ROLE_RULE, cwd=LANE_BR_FORM, env=LANE_READY_ENV, transcript=SL_TX,
   env_path=lane_ready_path(LANE_READY_FORM), config=LT_EMPTY)
sh("merge-role-proof: quoted heredoc: a lane's python body hands the backticked ready mark to os.system, so it is refused",
   'python3 - <<\'E\'\nimport os\nos.system("echo `' + SL_READY + '`")\nE', "deny", rule=ROLE_RULE, cwd=LANE_BR_FORM,
   env=LANE_READY_ENV, transcript=SL_TX, env_path=lane_ready_path(LANE_READY_FORM), config=LT_EMPTY)
for _ready_name, _ready_header, _ready_body in (
    ("a node body", "python3 a.py && node -", 'const cp = require("child_process");\ncp.execSync("echo `' + SL_READY + '`");'),
    ("a perl body", "python3 -V && perl -", 'system("echo `' + SL_READY + '`");'),
):
    sh("merge-role-proof: quoted heredoc: %s after a python command on the header line hands the ready mark to a shell, "
       "so it is refused" % _ready_name, _ready_header + " <<'E'\n" + _ready_body + "\nE", "deny", rule=ROLE_RULE,
       cwd=LANE_BR_FORM, env=LANE_READY_ENV, transcript=SL_TX, env_path=lane_ready_path(LANE_READY_FORM), config=LT_EMPTY)
