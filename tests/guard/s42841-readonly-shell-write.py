# section 42841
FAMILY = "readonly-shell-write"
# A read-only agent's shell write. An agent whose agent_type is in READ_ONLY (hooks/agent_brief.py, the one home of the
# read-only roles, read here by import and never typed) is refused a write in its shell call: a redirect (>, >>, 2>file,
# &>) to a target that is not a null device and not under the calling session's own scratchpad; tee to a file other than
# a null device; touch; mktemp that is not -u. The null device is /dev/null on Bash, and NUL or $null on PowerShell.
# On Bash NUL is a file name, so a redirect to it writes. A > inside [[ ]], (( )) or $(( )) is a comparison, and
# /dev/stdout, /dev/stderr and /dev/tty are streams, so none of those writes a file. The same forms inside an ssh
# remote command are refused too, and no scratchpad exemption applies there, since that path sits on the remote box.
# Why: a read-only audit agent could write files over ssh or in the shell by mistake.
# Decision guard-guards-mistakes-only: the guard stops a write Claude could make by mistake. A call with no agent_id
# is never judged, and a writing role keeps its verdict.

RO_RULE = "readonly-shell-write"
RO_AGENT = "a3e9c0d17b52f4a68"          # an agent's id on the payload, in the shape AGENT_ID accepts (see s07779)
RO_TEMP = os.path.join(ROOT, "tmp")     # the temp folder these cases read (TEMP_DIR), so the scratchpads sit under it
RO_SCRATCH = os.path.join(RO_TEMP, FAKE_SESSION, "scratchpad")         # this session's own scratchpad
RO_OTHER_SCRATCH = os.path.join(RO_TEMP, REAP_OTHER_SESSION, "scratchpad")  # another session's scratchpad
# The same two folders as a shell command names them. os.path.join puts backslashes in a Windows path, and the
# tokenizer and bash read a backslash as an escape, so a command carries the forward-slash form (slash, s00442).
# The cwd stays native.
RO_SCRATCH_CMD = slash(RO_SCRATCH)
RO_OTHER_SCRATCH_CMD = slash(RO_OTHER_SCRATCH)
RO_PROBE = "/tmp/ro-probe.txt"          # a write target that is neither a scratchpad nor a null device
RO_WRITE = "echo x > " + RO_PROBE
TEMP_DIR = RO_TEMP


def load_read_only_roles():
    """(sorted READ_ONLY names from hooks/agent_brief.py, None), or ([], the problem) when the home does not load.
    The hook exits 0 at import when its own import fails (fail open), so SystemExit is read as a broken home too."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("agent_brief_readonly_home", os.path.join(HERE, "agent_brief.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return sorted(module.READ_ONLY), None
    except (Exception, SystemExit) as exc:
        return [], "agent_brief's READ_ONLY set does not load: %s" % exc


RO_ROLES, RO_ROLES_PROBLEM = load_read_only_roles()


def ro_roles_check():
    """The read-only home loads and names roles. A set that loads empty would drop every role case below without a red."""
    if RO_ROLES_PROBLEM:
        return False, RO_ROLES_PROBLEM
    if not RO_ROLES:
        return False, "agent_brief's READ_ONLY set is empty, so no read-only role is judged"
    return True, "agent_brief's READ_ONLY names %d roles: %s" % (len(RO_ROLES), ", ".join(RO_ROLES))


def ro_refuse(name, command, agent_type="reviewer", tool="Bash", cwd=NOGIT, session=None, agent_id=RO_AGENT):
    """One case: the call is refused under this rule, and the reason names the rule."""
    sh(name, command, "deny", RO_RULE, tool=tool, cwd=cwd, session=session, agent_id=agent_id, agent_type=agent_type)


def ro_allow(name, command, agent_type="reviewer", tool="Bash", cwd=NOGIT, session=None, agent_id=RO_AGENT):
    """One case: the call is allowed, and prints nothing."""
    sh(name, command, "allow", tool=tool, cwd=cwd, session=session, agent_id=agent_id, agent_type=agent_type,
       silent=True)


# ---- A. The shell forms a read-only agent may not write with: a redirect, tee, touch, mktemp.
ro_refuse("readonly-shell-write: a > redirect to a file outside every scratchpad is refused", "echo x > " + RO_PROBE)
ro_refuse("readonly-shell-write: a >> append to a file outside every scratchpad is refused", "echo x >> " + RO_PROBE)
ro_refuse("readonly-shell-write: a 2> stderr redirect to a file is refused", "ls 2> " + RO_PROBE)
ro_refuse("readonly-shell-write: an &> redirect of both streams to a file is refused", "ls &> " + RO_PROBE)
ro_refuse("readonly-shell-write: tee to a file is refused", "ls | tee " + RO_PROBE)
ro_refuse("readonly-shell-write: tee -a to a file is refused", "ls | tee -a " + RO_PROBE)
ro_refuse("readonly-shell-write: touch of a file is refused", "touch " + RO_PROBE)
ro_refuse("readonly-shell-write: mktemp with no template is refused", "mktemp")
ro_refuse("readonly-shell-write: mktemp of a template is refused", "mktemp /tmp/ro-probe.XXXXXX")
ro_refuse("readonly-shell-write: mktemp -d of a template is refused", "mktemp -d /tmp/ro-probe.XXXXXX")
ro_refuse("readonly-shell-write: a relative > redirect from a repository cwd is refused", "echo x > out.txt", cwd=NOGIT)
ro_refuse("readonly-shell-write: a PowerShell > redirect to a file is refused", "Get-ChildItem > " + RO_PROBE,
          tool="PowerShell")

# NUL is a file name on Bash: bash has no NUL device, so the redirect creates a file named NUL (or nul).
ro_refuse("readonly-shell-write: a Bash 2>NUL redirect makes a file named NUL, so it is refused", "ls 2>NUL")
ro_refuse("readonly-shell-write: a Bash > nul redirect makes a file named nul, so it is refused", "ls > nul")
ro_refuse("readonly-shell-write: a Bash >NUL redirect with no space makes a file named NUL, so it is refused",
          "ls >NUL")

# A block device is a disk, not a null device. A real redirect after a comparison still writes.
ro_refuse("readonly-shell-write: a redirect to a block device, /dev/sda, is refused", "echo x > /dev/sda")
ro_refuse("readonly-shell-write: a redirect after a [[ ]] test is refused", "[[ a == b ]] && echo y > out.txt")
ro_refuse("readonly-shell-write: a redirect after $(( )) arithmetic is refused", "echo $((1+1)) > out.txt")
# A [[ or (( inside quotes is text, and the redirect after the quote still writes.
ro_refuse("readonly-shell-write: a [[ inside double quotes does not hide a redirect after it", 'echo "[[" > out.txt')
ro_refuse("readonly-shell-write: a (( inside single quotes does not hide a redirect after it", "echo '((' > out.txt")

# A write chained after a read is still a write: the deny holds for every segment.
ro_refuse("readonly-shell-write: ls && touch x is refused, the touch is chained", "ls && touch x")
ro_refuse("readonly-shell-write: a read chained with a redirect is refused", "cat f && echo y > " + RO_PROBE)

# String-aware: a comment opener or a lone quote inside text does not hide a live redirect.
ro_refuse("readonly-shell-write: a comment opener inside double quotes does not hide a redirect after the quote",
          'echo "# note" > ' + RO_PROBE)
ro_refuse("readonly-shell-write: a multi-line quoted string with a comment opener does not hide a redirect after it",
          'echo "one\n# two" > ' + RO_PROBE)
ro_refuse("readonly-shell-write: a lone apostrophe inside quotes does not hide a redirect after it",
          'echo "don\'t" > ' + RO_PROBE)
ro_refuse("readonly-shell-write: a quoted hash on one line does not hide a redirect on the next line",
          'grep "#" f\nls > ' + RO_PROBE)
ro_refuse("readonly-shell-write: a heredoc header's redirect is refused, and the body is text",
          "cat <<'EOF' > " + RO_PROBE + "\nbody line\nEOF")
ro_refuse("readonly-shell-write: a lone apostrophe in a heredoc body does not hide the header's redirect",
          "cat > " + RO_PROBE + " <<'EOF'\nDon't\nEOF")

# Another session's scratchpad is not this session's own: the exemption names the calling session only.
ro_refuse("readonly-shell-write: a redirect into another session's scratchpad is refused",
          "echo x > " + RO_OTHER_SCRATCH_CMD + "/ro-other.txt", session=FAKE_SESSION)

# ---- A2. A subshell, a command substitution, or arithmetic that runs commands: a write inside is a write of the call.
# Why: a group ( ) runs its text as commands, so a redirect or touch in it writes a file even when the outer call reads.
ro_refuse("readonly-shell-write: a touch after a cd inside a subshell is refused", "(cd /tmp && touch f)")
ro_refuse("readonly-shell-write: a redirect inside a subshell is refused", "(echo hi > out.txt)")
ro_refuse("readonly-shell-write: a redirect after a cd inside a subshell is refused", "(cd /tmp; echo hi > out.txt)")
ro_refuse("readonly-shell-write: a touch inside a bare subshell is refused", "(touch f)")
ro_refuse("readonly-shell-write: a touch in a subshell chained after a read subshell is refused", "(ls) && (touch f)")
ro_refuse("readonly-shell-write: a redirect inside a subshell with spaces in the parentheses is refused",
          "( echo hi > out.txt )")
# Why: a backquote or $( ) runs its text as a command, so a write in it is a write of the call.
ro_refuse("readonly-shell-write: a touch in a backquote command substitution is refused", "echo `(touch f)`")
# Why: a $(( )) that is not arithmetic runs its text as a command, so the writes in it count.
ro_refuse("readonly-shell-write: a subshell inside $(( )) within double quotes, with a touch, is refused",
          'echo "$((touch f); (touch g))"')
# Why: a [[ that does not start a command is an ordinary word, so a > after it, with no ]], is a redirect.
ro_refuse("readonly-shell-write: a > after an unclosed [[ argument is a redirect, so it is refused",
          "echo [[ x > out.txt")
# Why: a # or a lone quote inside a string does not end the string, so a redirect after it in a subshell still writes.
ro_refuse("readonly-shell-write: a # in a string inside a subshell does not hide a redirect after it",
          '(echo "# x" > out.txt)')
ro_refuse("readonly-shell-write: a # on a second line of a string inside a subshell does not hide a redirect",
          '(echo "one\n# two" > out.txt)')
ro_refuse("readonly-shell-write: a lone apostrophe in a string inside a subshell does not hide a redirect",
          '(echo "don\'t" > out.txt)')
# Why: a subshell of reads writes nothing, so it stays allowed.
ro_allow("readonly-shell-write: a read-only subshell is allowed", "(ls)")
ro_allow("readonly-shell-write: a read-only subshell after a cd is allowed", "(cd /tmp && ls)")
# Why: text that only looks like a subshell, inside quotes, is an argument, so it writes nothing.
ro_allow("readonly-shell-write: a subshell's text in double quotes is an argument, allowed", 'echo "(touch f)"')
ro_allow("readonly-shell-write: a subshell's text inside single quotes to grep is an argument, allowed",
         "grep '(echo hi > out.txt)' f")

# ---- B. Over ssh: the same forms, inside the remote command. No scratchpad exemption applies there.
ro_refuse("readonly-shell-write: an ssh remote command's > redirect to a file is refused", "ssh host 'cat x > /tmp/y'")
ro_refuse("readonly-shell-write: an ssh remote command's >> append to a file is refused", "ssh host 'cat x >> /tmp/y'")
ro_refuse("readonly-shell-write: an ssh remote command's touch is refused", 'ssh host "touch /tmp/z"')
ro_refuse("readonly-shell-write: an ssh remote command's mktemp is refused", "ssh host mktemp")
ro_refuse("readonly-shell-write: an ssh remote command's tee to a file is refused", "ssh host 'ls | tee /tmp/y'")
ro_refuse("readonly-shell-write: an ssh touch of this session's scratchpad path is refused, the path is remote",
          'ssh host "touch %s/x"' % RO_SCRATCH_CMD, session=FAKE_SESSION)

# ---- C. Every read-only role in agent_brief.READ_ONLY is judged, whatever its case or plugin prefix.
for _role in (RO_ROLES or ["reviewer"]):   # a broken home still gets one case, which goes red
    ro_refuse("readonly-shell-write: read-only role %s, a redirect to a file, is refused" % _role, RO_WRITE,
              agent_type=_role)
ro_refuse("readonly-shell-write: a plugin-prefixed read-only role (x:reviewer) is refused", RO_WRITE,
          agent_type="x:reviewer")
ro_refuse("readonly-shell-write: a read-only role in upper case (REVIEWER) is refused", RO_WRITE, agent_type="REVIEWER")
ro_refuse("readonly-shell-write: a read-only role in lower case (explore) is refused", RO_WRITE, agent_type="explore")

# ---- D. Allowed for a read-only agent: reads, the null devices, and text that only looks like a write.
ro_allow("readonly-shell-write: a read-only agent's ls is allowed", "ls")
ro_allow("readonly-shell-write: a read-only agent's cat of a file is allowed", "cat f")
ro_allow("readonly-shell-write: a read-only agent's grep of a file is allowed", "grep -n needle notes.txt")
ro_allow("readonly-shell-write: a read-only agent's ssh read of a remote file is allowed",
         "ssh host 'cat /etc/os-release'")
ro_allow("readonly-shell-write: 2>&1 merges a stream and writes no file", "ls 2>&1")
ro_allow("readonly-shell-write: >/dev/null discards to the null device", "ls >/dev/null")
ro_allow("readonly-shell-write: 2>/dev/null discards to the null device", "ls 2>/dev/null")
ro_allow("readonly-shell-write: both streams to the null device are allowed", "ls > /dev/null 2>&1")
ro_allow("readonly-shell-write: tee to /dev/null writes no file", "ls | tee /dev/null")
ro_allow("readonly-shell-write: mktemp -u prints a name and creates nothing", "mktemp -u /tmp/ro-probe.XXXXXX")
ro_allow("readonly-shell-write: PowerShell 2>$null is the null device, allowed", "Get-ChildItem 2>$null",
         tool="PowerShell")
ro_allow("readonly-shell-write: PowerShell ls 2>$null is the null device, allowed", "ls 2>$null", tool="PowerShell")
ro_allow("readonly-shell-write: PowerShell ls 2>NUL is the null device, allowed", "ls 2>NUL", tool="PowerShell")

ro_allow("readonly-shell-write: a > inside double quotes is text, allowed", 'echo "a > b"')
ro_allow("readonly-shell-write: a > inside single quotes is text, allowed", "grep '>' f")
ro_allow("readonly-shell-write: a hash inside quotes is text, allowed", 'grep "# x" f')
ro_allow("readonly-shell-write: a redirect after a comment opener is inside the comment, allowed",
         "echo hi # > " + RO_PROBE)
ro_allow("readonly-shell-write: the word tee as a grep argument is text, allowed", "grep tee notes.txt")
ro_allow("readonly-shell-write: the word touch as a grep argument is text, allowed", "grep -n touch notes.txt")
ro_allow("readonly-shell-write: a > in a heredoc body is text, allowed", "cat <<'EOF'\nif a > b\nEOF")
ro_allow("readonly-shell-write: a lone apostrophe and a > in a heredoc body is text, allowed",
         "cat <<'EOF'\nDon't > here\nEOF")
ro_allow("readonly-shell-write: a write command named in a heredoc body is text, allowed",
         "cat <<'EOF'\ntouch " + RO_PROBE + "\nEOF")
ro_allow("readonly-shell-write: a comment opener in a heredoc body is text, allowed",
         "cat <<'EOF'\n# note > x\nEOF")
ro_allow("readonly-shell-write: a double-quoted string over two lines with a line starting > is text, allowed",
         'echo "first\n> second"')

# A > that a shell reads as a comparison, or that goes to a stream or the terminal, writes no file.
ro_allow("readonly-shell-write: a > comparison inside $(( )) arithmetic is not a redirect, allowed", "echo $((3 > 2))")
ro_allow("readonly-shell-write: a > string comparison inside [[ ]] is not a redirect, allowed",
         '[[ "a" > "b" ]] && echo y')
ro_allow("readonly-shell-write: a > comparison inside (( )) is not a redirect, allowed", "(( 3 > 2 )) && echo y")
ro_allow("readonly-shell-write: a > comparison inside [[ ]] after a command is not a redirect, allowed",
         "[[ 3 > 2 ]] && echo y")
ro_allow("readonly-shell-write: a > comparison with spaces inside $(( )) is not a redirect, allowed", "echo $(( 3 > 2 ))")
ro_allow("readonly-shell-write: a > in a ternary inside an assignment's $(( )) is not a redirect, allowed",
         "x=$(( a > b ? 1 : 0 ))")
ro_allow("readonly-shell-write: a redirect to /dev/stderr is a stream, allowed", "echo x > /dev/stderr")
ro_allow("readonly-shell-write: a redirect to /dev/stdout with no space is a stream, allowed", "echo x >/dev/stdout")
ro_allow("readonly-shell-write: a redirect to /dev/tty is the terminal, not a file, allowed", "echo x > /dev/tty")

# ---- E. Allowed for a read-only agent: writes into its own scratchpad, the session that owns it.
ro_allow("readonly-shell-write: a read-only agent's redirect into its own scratchpad is allowed",
         "echo x > " + RO_SCRATCH_CMD + "/ro-own.txt", session=FAKE_SESSION)
ro_allow("readonly-shell-write: a tee into its own scratchpad is allowed",
         "ls | tee " + RO_SCRATCH_CMD + "/ro-own-tee.txt", session=FAKE_SESSION)
ro_allow("readonly-shell-write: touch of a file in its own scratchpad is allowed",
         "touch " + RO_SCRATCH_CMD + "/ro-own-touch.txt", session=FAKE_SESSION)
ro_allow("readonly-shell-write: mktemp of a template in its own scratchpad is allowed",
         "mktemp " + RO_SCRATCH_CMD + "/ro-own.XXXXXX", session=FAKE_SESSION)
ro_allow("readonly-shell-write: a relative redirect from a cwd inside its own scratchpad is allowed",
         "echo x > out.txt", cwd=os.path.join(RO_SCRATCH, "notes"), session=FAKE_SESSION)
# The real layout: this session's scratchpad under the scratchpad base (s00442 SCRATCH_BASE, named by
# CLAUDE_SCRATCHPAD_BASE in `env`), which gettempdir() does not name, so TEMP_DIR (RO_TEMP) stays out of it. The
# guard writes its writer record into the scratchpad (`.writers`), so the folder sits in this run's folder.
# TEMP_DIR must exist, or gettempdir() skips it for /tmp, which is the base this case must stay out of.
os.makedirs(RO_TEMP, exist_ok=True)
RO_REAL_SCRATCH = os.path.join(SCRATCH_BASE, "ro-real", "-home-user-claude-settings", FAKE_SESSION, "scratchpad")
sh("readonly-shell-write: a read-only agent's redirect into its own scratchpad under the scratchpad base is allowed",
   "echo x > " + slash(RO_REAL_SCRATCH) + "/ro-real.txt", "allow", tool="Bash", cwd=NOGIT, session=FAKE_SESSION,
   agent_id=RO_AGENT, agent_type="reviewer", env=SCRATCH_BASE_ENV, silent=True)

# The app's `s\<number>\scratchpad` layout holds no session id, so the session's own scratchpad is the folder the
# payload's `scratchpad_dir` names. Another number's scratchpad is another session's and stays refused.
RO_S_OWN = os.path.join(SCRATCH_BASE, "s", "545567751018", "scratchpad")
RO_S_OTHER = os.path.join(SCRATCH_BASE, "s", "338025074277", "scratchpad")
sh("readonly-shell-write: a reviewer's redirect into its own s-number scratchpad, named by the payload, is allowed",
   "echo x > " + slash(RO_S_OWN) + "/ro-s.txt", "allow", tool="Bash", cwd=NOGIT, session=FAKE_SESSION,
   agent_id=RO_AGENT, agent_type="reviewer", env=SCRATCH_BASE_ENV, scratchpad_dir=RO_S_OWN, silent=True)
sh("readonly-shell-write: a reviewer's redirect into another s-number scratchpad is refused",
   "echo x > " + slash(RO_S_OTHER) + "/ro-s.txt", "deny", RO_RULE, tool="Bash", cwd=NOGIT, session=FAKE_SESSION,
   agent_id=RO_AGENT, agent_type="reviewer", env=SCRATCH_BASE_ENV, scratchpad_dir=RO_S_OWN)
sh("readonly-shell-write: a reviewer's redirect into an s-number scratchpad is refused when the payload names none",
   "echo x > " + slash(RO_S_OWN) + "/ro-s.txt", "deny", RO_RULE, tool="Bash", cwd=NOGIT, session=FAKE_SESSION,
   agent_id=RO_AGENT, agent_type="reviewer", env=SCRATCH_BASE_ENV)

# ---- F. Not judged: a writing role, the orchestrator, and a call that names no read-only role.
ro_allow("readonly-shell-write: a builder's redirect to a file is allowed", RO_WRITE, agent_type="builder")
ro_allow("readonly-shell-write: a test-author's touch of a file is allowed", "touch " + RO_PROBE,
         agent_type="test-author")
ro_allow("readonly-shell-write: a builder's ssh touch is allowed", 'ssh host "touch /tmp/z"', agent_type="builder")
sh("readonly-shell-write: an orchestrator call with no agent is judged by no read-only rule, a redirect is allowed",
   RO_WRITE, "allow", silent=True)
ro_allow("readonly-shell-write: a call with a read-only agent_type and no agent_id is not judged", RO_WRITE,
         agent_id=None)
ro_allow("readonly-shell-write: a call with an agent_id and no agent_type is not judged", RO_WRITE,
         agent_type=None)


# ---- H. E7, the git verbs. A read-only agent moves no checkout it does not own: its git verbs that change the files or the
# branch are refused in a checkout that is not its own home or its own red-run folder. The verbs are SESSION_HOME_GIT_VERBS
# (hooks/guard_checkout.py), read by the rule and not copied here. The stash reads pass (STASH_READ_ACTIONS), and so do the
# git reads. Why: an Explore agent ran `git checkout -q --detach` in another session's clean checkout, and that session's
# test run then read the moved code (decision readonly-agent-moves-no-checkout).
E7_HOME_AGENT = "e7b1home0000000001"          # a reviewer whose linked worktree is its recorded home
E7_RED_AGENT = "e7c2red00000000002"           # a reviewer whose red-run folder sits under the primary
E7_CLEAN = SUBJCLEAN                          # a real checkout, clean tree, no stash: the incident's kind of checkout
E7_HOME_REPO = os.path.join(ROOT, "e7-home")  # the primary of the two folders below
E7_HOME = os.path.join(E7_HOME_REPO, ".claude", "worktrees", "agent-" + E7_HOME_AGENT)
E7_RED = os.path.join(E7_HOME_REPO, ".claude", "worktrees", "agent-" + E7_RED_AGENT + "-1")
E7_TEMP_REPO = os.path.join(RO_TEMP, "e7-temp-repo")  # a repo under the temp folder: a throwaway, exempt
E7_OUT = os.path.join(ROOT, "fetch-out")      # a fetcher's own output folder, outside every scratchpad


def build_e7_home():
    """The reviewer's linked worktree, under its primary's .claude/worktrees, and its red-run folder."""
    make_repo(E7_HOME_REPO, {"f.txt": "base\n"})
    run_vcs(E7_HOME_REPO, "worktree", "add", "-q", E7_HOME, "-b", "e7-home")
    os.makedirs(E7_RED, exist_ok=True)


def build_e7_temp():
    """A repo under the temp folder, so the guard reads it as a throwaway."""
    make_repo(E7_TEMP_REPO, {"f.txt": "base\n"})


lazy_fixture([E7_HOME_REPO, E7_HOME, E7_RED], build_e7_home)
lazy_fixture([E7_TEMP_REPO], build_e7_temp)

# A repo unrelated to E7_HOME's clone: no origin, so it is no separate clone of it, and it sits under ROOT but outside
# RO_TEMP, the folder the guard reads as the temp folder (TEMP_DIR), so the temp exemption does not apply.
E7_UNRELATED = os.path.join(ROOT, "e7-unrelated")


def build_e7_unrelated():
    """A repo with no origin, in no checkout of E7_HOME's clone, outside the temp folder."""
    make_repo(E7_UNRELATED, {"f.txt": "other\n"})


lazy_fixture([E7_UNRELATED], build_e7_unrelated)


def e7_refuse(name, command, tool="Bash", cwd=E7_CLEAN, rule=RO_RULE, agent_type="Explore", agent_id=RO_AGENT,
              carries=(), lacks=()):
    """One case: an agent runs `command` in `cwd` (an Explore with no home, unless the caller names a role and an id),
    and the call is refused under `rule`. `carries` and `lacks` pin the words of the printed reason (see add)."""
    sh(name, command, "deny", rule, tool=tool, cwd=cwd, agent_id=agent_id, agent_type=agent_type, carries=carries,
       lacks=lacks)


def e7_allow(name, command, cwd=E7_CLEAN, tool="Bash", agent_type="Explore", agent_id=RO_AGENT):
    """One case: the call is allowed, and prints nothing."""
    sh(name, command, "allow", tool=tool, cwd=cwd, agent_id=agent_id, agent_type=agent_type, silent=True)


# The verbs that change files or a branch, from an Explore with no home in a clean checkout it does not own.
e7_refuse("readonly-shell-write: an Explore with no home runs git checkout --detach in a clean checkout, the E7 incident, is refused",
          "git checkout -q --detach")
# Why the words: a reviewer has no worktree of its own to switch in, so the remedy names the reads that need no switch,
# and sends the work to no agent's own worktree.
e7_refuse("readonly-shell-write: an Explore with no home runs git switch to a branch is refused", "git switch main",
          carries=("git show ", ":<path>", "git diff origin/", "...origin/", "red-run "),
          lacks=("who works in", "its own worktree", "assigns it to a reviewer"))
e7_refuse("readonly-shell-write: an Explore with no home runs git checkout of a path is refused", "git checkout -- f.txt")
e7_refuse("readonly-shell-write: an Explore with no home runs git reset is refused", "git reset")
e7_refuse("readonly-shell-write: an Explore with no home runs git reset with a soft mode and a revision is refused",
          "git reset --soft HEAD~1")
e7_refuse("readonly-shell-write: an Explore with no home runs git stash is refused", "git stash")
e7_refuse("readonly-shell-write: an Explore with no home runs git stash push is refused", "git stash push -m x")
e7_refuse("readonly-shell-write: an Explore with no home runs git restore of a path is refused", "git restore f.txt")
e7_refuse("readonly-shell-write: an Explore with no home runs git checkout inside bash -c is refused",
          "bash -c 'git checkout --detach'")
e7_refuse("readonly-shell-write: an Explore with no home runs git checkout in PowerShell is refused",
          "git checkout -q --detach", tool="PowerShell")
e7_refuse("readonly-shell-write: an Explore with no home runs git pull is refused", "git pull")
e7_refuse("readonly-shell-write: an Explore with no home runs git commit is refused", "git commit -m x")
# A worktree add inside the primary's .claude/worktrees is refused by hand-made-worktree, which runs before this rule.
sh("hand-made-worktree: an Explore's git worktree add inside its primary's .claude/worktrees is refused",
   "git worktree add %s -b probe" % slash(os.path.join(E7_CLEAN, ".claude", "worktrees", "probe")), "deny",
   "hand-made-worktree", cwd=E7_CLEAN, agent_id=RO_AGENT, agent_type="Explore")

# The git reads and the stash reads pass for an Explore with no home.
e7_allow("readonly-shell-write: an Explore's git show of a revision is allowed", "git show HEAD")
e7_allow("readonly-shell-write: an Explore's git diff is allowed", "git diff")
e7_allow("readonly-shell-write: an Explore's git log is allowed", "git log --oneline -3")
e7_allow("readonly-shell-write: an Explore's git status is allowed", "git status")
e7_allow("readonly-shell-write: an Explore's git blame is allowed", "git blame f.txt")
e7_allow("readonly-shell-write: an Explore's git fetch is allowed", "git fetch origin")
e7_allow("readonly-shell-write: an Explore's git stash list is allowed", "git stash list")
e7_allow("readonly-shell-write: an Explore's git stash show is allowed", "git stash show")
e7_allow("readonly-shell-write: an Explore's git stash create is allowed", "git stash create")
e7_allow("readonly-shell-write: an Explore's git worktree list is allowed", "git worktree list")
e7_allow("readonly-shell-write: an Explore's git -h is allowed", "git -h")
e7_allow("readonly-shell-write: an Explore's git --help is allowed", "git --help")
e7_allow("readonly-shell-write: git checkout as text in an echo is allowed", 'echo "git checkout --detach"')
e7_allow("readonly-shell-write: git checkout as a grep pattern is allowed", 'grep "git checkout" notes.txt')

# The calls that may move a checkout: a reviewer in its own home or its own red-run folder, a builder, the main session,
# and a repo under the temp folder.
e7_allow("readonly-shell-write: a reviewer in its own worktree home checks out a detached head, allowed",
         "git checkout --detach origin/x", cwd=E7_HOME, agent_type="reviewer", agent_id=E7_HOME_AGENT)
e7_allow("readonly-shell-write: a reviewer in its home runs git -C its home switch, allowed",
         "git -C %s switch b" % slash(E7_HOME), cwd=E7_HOME, agent_type="reviewer", agent_id=E7_HOME_AGENT)
e7_allow("readonly-shell-write: a reviewer in its own red-run folder checks out, allowed",
         "git checkout --detach origin/x", cwd=E7_RED, agent_type="reviewer", agent_id=E7_RED_AGENT)
e7_allow("readonly-shell-write: a builder checks out a new branch, allowed", "git checkout -b feat", agent_type="builder")
sh("readonly-shell-write: a main session with no agent checks out main, allowed", "git checkout main", "allow",
   tool="Bash", cwd=E7_CLEAN, agent_id=None, agent_type=None, silent=True)
e7_allow("readonly-shell-write: an Explore in a repo under the temp folder checks out, allowed",
         "git checkout --detach", cwd=E7_TEMP_REPO)

# A shared checkout is one the agent does not own. `gh pr checkout` switches its branch with no `git` word in the call,
# and a folder named through a shell variable is unknown, so it is not shown to be the agent's own.
e7_refuse("readonly-shell-write: shared checkout, an Explore's gh pr checkout is refused", "gh pr checkout 123")
e7_refuse("readonly-shell-write: shared checkout, a reviewer's gh pr checkout --detach is refused",
          "gh pr checkout 123 --detach", agent_type="reviewer")
e7_refuse('readonly-shell-write: shared checkout, git -C "$D" switch is refused', 'git -C "$D" switch main')
e7_refuse('readonly-shell-write: shared checkout, git -C "$D" checkout is refused', 'git -C "$D" checkout main')
e7_refuse("readonly-shell-write: shared checkout, a comment opener in a string does not hide a later gh pr checkout",
          'echo "# note"; gh pr checkout 123')
e7_refuse("readonly-shell-write: shared checkout, a lone apostrophe in a string does not hide a later gh pr checkout",
          'echo "don\'t" && gh pr checkout 123')
# `co` is the alias for `pr checkout` in gh's default config.
e7_refuse("readonly-shell-write: shared checkout, an Explore's gh co, the default alias of pr checkout, is refused",
          "gh co 123")
e7_refuse("readonly-shell-write: shared checkout, a reviewer with no home runs git switch is refused", "git switch main",
          agent_type="reviewer")
e7_refuse("readonly-shell-write: shared checkout, git checkout -b is refused", "git checkout -b x")

e7_allow("readonly-shell-write: shared checkout, gh pr view is allowed", "gh pr view 123")
e7_allow("readonly-shell-write: shared checkout, gh pr diff is allowed", "gh pr diff 123")
e7_allow("readonly-shell-write: shared checkout, gh pr checks is allowed", "gh pr checks 123")
e7_allow('readonly-shell-write: shared checkout, git -C "$D" log is allowed', 'git -C "$D" log')
e7_allow('readonly-shell-write: shared checkout, git -C "$D" show is allowed', 'git -C "$D" show HEAD')
e7_allow("readonly-shell-write: shared checkout, gh pr checkout as quoted text is allowed", 'echo "gh pr checkout 1"')
e7_allow("readonly-shell-write: shared checkout, gh pr checkout in a comment is allowed", "# gh pr checkout 1")
e7_allow("readonly-shell-write: shared checkout, gh pr checkout on a line of a multi-line string is allowed",
         'echo "one # two\ngh pr checkout 1"')
e7_allow("readonly-shell-write: shared checkout, a builder's gh pr checkout in its own worktree is allowed",
         "gh pr checkout 123", cwd=E7_HOME, agent_type="builder", agent_id=E7_HOME_AGENT)
e7_allow("readonly-shell-write: shared checkout, a reviewer's gh pr checkout in its own worktree is allowed",
         "gh pr checkout 123", cwd=E7_HOME, agent_type="reviewer", agent_id=E7_HOME_AGENT)
# Reads that sit near the refused forms: a gh read, a search for the words, and a cd to an unnamed folder before a read.
e7_allow("readonly-shell-write: shared checkout, gh run view is allowed", "gh run view 1")
e7_allow("readonly-shell-write: shared checkout, a gh api read of a pull request is allowed", "gh api repos/o/r/pulls/1")
e7_allow("readonly-shell-write: shared checkout, rg for gh pr checkout is allowed", 'rg "gh pr checkout" .')
e7_allow('readonly-shell-write: shared checkout, cd "$D" then git log is allowed', 'cd "$D" && git log')
e7_allow('readonly-shell-write: shared checkout, cd "$D" then ls is allowed', 'cd "$D" && ls')
e7_allow("readonly-shell-write: shared checkout, a queued red-run is allowed",
         "compile-queue run -- ~/.claude/bin/red-run origin/main -- python3 lint/x.py")

# The role decides, not the folder: a builder switches the shared checkout under this rule.
e7_allow("readonly-shell-write: shared checkout, a builder's gh pr checkout in the shared folder is allowed by this rule",
         "gh pr checkout 123", agent_type="builder")
e7_refuse('readonly-shell-write: shared checkout, cd "$D" then git switch is refused', 'cd "$D" && git switch main')
e7_refuse('readonly-shell-write: shared checkout, cd "$D" then gh pr checkout is refused', 'cd "$D" && gh pr checkout 1')

# A throwaway the same call makes under the temp folder, from a cwd outside any repo. The folder does not exist yet.
RO_NEW = slash(os.path.join(RO_TEMP, "ro-new"))
RO_URL = "https://example.test/r.git"
ro_allow("readonly-shell-write: throwaway, mkdir, cd and git init then commit in a new temp folder is allowed",
         "mkdir -p %s && cd %s && git init -q && git commit --allow-empty -m x" % (RO_NEW, RO_NEW))
ro_allow("readonly-shell-write: throwaway, git clone into a new temp folder then cd and checkout is allowed",
         "git clone -q %s %s && cd %s && git checkout abc" % (RO_URL, RO_NEW, RO_NEW))
ro_allow('readonly-shell-write: throwaway, mkdir, cd "$D" and git init then commit is allowed',
         'D=%s; mkdir -p "$D" && cd "$D" && git init -q && git commit --allow-empty -m x' % RO_NEW)
ro_allow('readonly-shell-write: throwaway, git clone into "$D" then cd "$D" and checkout is allowed',
         'D=%s; git clone -q %s "$D" && cd "$D" && git checkout abc' % (RO_NEW, RO_URL))
ro_allow("readonly-shell-write: throwaway, git -C a new temp folder checkout is allowed",
         "git -C %s checkout abc" % RO_NEW)
ro_allow('readonly-shell-write: throwaway, cd "$D" to an existing temp folder then git commit is allowed',
         'D=%s; cd "$D" && git commit -m x' % slash(E7_TEMP_REPO))
ro_allow("readonly-shell-write: throwaway, git clone into a new temp folder then cd and gh pr checkout is allowed",
         "git clone -q %s %s && cd %s && gh pr checkout 1" % (RO_URL, RO_NEW, RO_NEW))

# A cd into a folder the call does not make may fail. After `;`, a newline or `|| true` the next command then runs in the
# shared checkout.
RO_GONE = slash(os.path.join(RO_TEMP, "ro-gone"))     # does not exist, and no call here makes it
for _label, _command in (
        ("cd a missing folder; gh pr checkout", "cd %s; gh pr checkout 1"),
        ("cd a missing folder; bash -c git switch", 'cd %s; bash -c "git switch main"'),
        ("cd a missing folder, newline, gh pr checkout", "cd %s\ngh pr checkout 1"),
        ("cd a missing folder, newline, bash -c git switch", 'cd %s\nbash -c "git switch main"')):
    e7_refuse("readonly-shell-write: shared checkout, %s is refused" % _label, _command % RO_GONE)
# A plain git verb after such a cd is refused by a rule that runs before the read-only arm, so these name that rule.
for _rule, _label, _command in (
        ("conflict-markers", "cd a missing folder || true; git switch", "cd %s || true; git switch main"),
        ("conflict-markers", "cd a missing folder; git switch", "cd %s; git switch main"),
        ("conflict-markers", "cd a missing folder; git checkout", "cd %s; git checkout main"),
        ("shared-tree", "cd a missing folder; git reset --hard", "cd %s; git reset --hard")):
    e7_refuse("%s: shared checkout, %s is refused" % (_rule, _label), _command % RO_GONE, rule=_rule)
RO_ELSE = slash(os.path.join(RO_TEMP, "ro-other"))    # missing too, and not the folder the call makes
e7_refuse("conflict-markers: shared checkout, mkdir of one folder then cd into another missing one; git switch is refused",
          "mkdir -p %s; cd %s; git switch main" % (RO_NEW, RO_ELSE), rule="conflict-markers")
e7_refuse("readonly-shell-write: shared checkout, mkdir of one folder then cd into another missing one; gh pr checkout is refused",
          "mkdir -p %s; cd %s; gh pr checkout 1" % (RO_NEW, RO_ELSE))
# The call makes the folder, but the cd may still fail, and only `&&` all the way to the switch stops it there.
for _label, _command in (
        ("mkdir; cd into it; gh pr checkout", "mkdir -p %s; cd %s; gh pr checkout 1"),
        ("mkdir && cd into it || true && gh pr checkout", "mkdir -p %s && cd %s || true && gh pr checkout 1"),
        ("mkdir && cd into it && true; gh pr checkout", "mkdir -p %s && cd %s && true; gh pr checkout 1")):
    e7_refuse("readonly-shell-write: shared checkout, %s is refused" % _label, _command % (RO_NEW, RO_NEW))
# Wrapped text after a cd into an unnamed folder is in no named folder, even when the call's cwd is a throwaway the
# agent may switch. Nested, because the guard reads one level of wrapped text a second time.
e7_refuse('readonly-shell-write: an Explore in a temp repo runs cd "$D" && a nested bash -c gh pr checkout, refused',
          "cd \"$D\" && bash -c \"bash -c 'gh pr checkout 1'\"", cwd=E7_TEMP_REPO)
# A worktree add is not counted as making its folder. The cwd is in no repo, where hand-made-worktree does not speak.
ro_refuse("readonly-shell-write: git worktree add && cd into it && gh pr checkout is refused",
          "git worktree add %s && cd %s && gh pr checkout 1" % (RO_NEW, RO_NEW))
ro_refuse("readonly-shell-write: known false alarm, debt readonly-cd-join-remedy, a commit after `;` in a new temp repo",
          "mkdir -p %s; cd %s && git init -q; git commit --allow-empty -m x" % (RO_NEW, RO_NEW))
e7_allow("readonly-shell-write: throwaway, mkdir; then cd into it && git init is allowed",
         "mkdir -p %s; cd %s && git init -q" % (RO_NEW, RO_NEW))
e7_allow("readonly-shell-write: throwaway, git clone into a new temp folder then cd and git log is allowed",
         "git clone -q %s %s && cd %s && git log" % (RO_URL, RO_NEW, RO_NEW))

# A reviewer with a recorded home moves the primary checkout of that home. Rule 0 (other-checkout) reads both forms and
# refuses them before the readonly arm runs, so the rule named is other-checkout. The cwd is inside the home, so
# worktree-home passes.
e7_refuse("other-checkout: a reviewer with a home runs git -C its primary checkout --detach is refused",
          "git -C %s checkout --detach" % slash(E7_HOME_REPO), cwd=E7_HOME, rule="other-checkout",
          agent_type="reviewer", agent_id=E7_HOME_AGENT)
e7_refuse("other-checkout: a reviewer with a home cd's into its primary checkout and switches main is refused",
          "cd %s && git switch main" % slash(E7_HOME_REPO), cwd=E7_HOME, rule="other-checkout",
          agent_type="reviewer", agent_id=E7_HOME_AGENT)
# The readonly arm's home branch: the folder is in no checkout of this clone, so other-checkout passes it, and it is
# no home, red-run folder, temp folder or scratchpad, so readonly-shell-write refuses it.
e7_refuse("readonly-shell-write: a reviewer with a home runs git -C an unrelated repo's checkout --detach is refused",
          "git -C %s checkout --detach" % slash(E7_UNRELATED), cwd=E7_HOME,
          agent_type="reviewer", agent_id=E7_HOME_AGENT)

# Open false alarms of this rule, pinned as main judges them today: this change moves neither outcome. A fetcher (an
# Explore agent, a read-only role) redirects a fetched page into its own output folder, which no scratchpad holds, so main
# refuses it. A fix to that false alarm flips this row, and the row is re-pinned then.
ro_refuse("readonly-shell-write: gripe, a fetcher's redirect of a page into its own output folder is refused, as on main",
          "curl -sS https://example.test/doc.html > " + slash(os.path.join(E7_OUT, "doc.html")), agent_type="Explore",
          cwd=NOGIT)
# A checkout outside the temp folder these cases read, and a link in this session's scratchpad that leads into it.
RO_CHECKOUT = os.path.join(ROOT, "ro-checkout")
RO_CHECKOUT_CMD = slash(RO_CHECKOUT)


def build_ro_checkout():
    make_repo(RO_CHECKOUT, {"f.txt": "base\n"})
    if LINKS_MADE:
        os.makedirs(RO_SCRATCH, exist_ok=True)
        os.symlink(RO_CHECKOUT, os.path.join(RO_SCRATCH, "ro-link"), target_is_directory=True)


lazy_fixture([RO_CHECKOUT], build_ro_checkout)

# ---- F2. A descriptor duplicate before a `)` writes no file.
for _name, _command in (
        ("a loop with 2>&1 in a substitution", 'for f in a.txt b.txt; do out=$(grep -n x "$f" 2>&1); echo "$out"; done'),
        ("2>&1 before the ) of a substitution", "x=$(git status 2>&1)"),
        ("2>&1 before the ) of a python3 -c substitution", 'out=$(python3 -c "print(1)" 2>&1)'),
        ("2>&1 before the ) of a subshell", "(ls 2>&1)"),
        (">&2 before the ) of a subshell", "(cd /tmp && ls >&2)")):
    ro_allow("readonly-shell-write: %s is allowed" % _name, _command)
# The near twins: a `)` after a redirect that names a file.
ro_refuse("readonly-shell-write: a redirect to a file named 1 before a ) is refused", "(ls >1)")
ro_refuse("readonly-shell-write: >& of a file name before a ) is refused", "(ls >&out.txt)")
ro_refuse("readonly-shell-write: a file redirect after 2>&1 inside a substitution is refused",
          "x=$(ls 2>&1 > out.txt)")


# ---- F3. A folder the same call makes in its own scratchpad.
def ro_made(name, folder, expected="deny", make=None):
    """One case: a reviewer in a checkout makes `folder`, moves into it and writes a file there."""
    command = "%s && cd %s && cat > f <<'EOF'\nx\nEOF" % (make or "mkdir -p " + folder, folder)
    (ro_allow if expected == "allow" else ro_refuse)("readonly-shell-write: " + name, command, cwd=RO_CHECKOUT,
                                                     session=FAKE_SESSION)


ro_made("a write into a scratchpad folder the call makes is allowed", RO_SCRATCH_CMD + "/ro-new/deep", "allow")
ro_made("a write into a checkout folder the call makes is refused", RO_CHECKOUT_CMD + "/ro-new")
ro_made("a write into another session's scratchpad folder the call makes is refused", RO_OTHER_SCRATCH_CMD + "/ro-new")
ro_made("a write into a made folder that .. takes out of the scratchpad is refused",
        RO_SCRATCH_CMD + "/../../ro-escape")
ro_made("a write into a made folder named by a variable is refused", '"$RO_UNSET/new"')
ro_made("a write into a mktemp folder is refused", '"$d"', make="d=$(mktemp -d)")
if LINKS_MADE:
    ro_made("a write into a made folder reached through a link that leaves the scratchpad is refused",
            RO_SCRATCH_CMD + "/ro-link/new")

# ---- F4. A heredoc body fed to a script is text; one a shell may run is read.
ro_allow("readonly-shell-write: a quoted heredoc holding > and : > fed to python3 - is allowed",
         "python3 - <<'EOF'\nif 2 > 1:\n    print(': > x')\nEOF", cwd=RO_CHECKOUT, session=FAKE_SESSION)
ro_allow("readonly-shell-write: a quoted python3 - heredoc whose strings hold backticks and > is allowed",
         "python3 - <<'EOF'\nF = \"```\\nx > y\\n```\"\nP = {'q': '> ```', 'c': '<!-- n -->', 'r': '`date > x`'}\nEOF",
         cwd=RO_CHECKOUT, session=FAKE_SESSION)
ro_refuse("readonly-shell-write: an unquoted python3 - heredoc whose substitution writes into a checkout is refused",
          "python3 - <<EOF\nprint('$(date > %s/x)')\nEOF" % RO_CHECKOUT_CMD, cwd=RO_CHECKOUT, session=FAKE_SESSION)
ro_refuse("readonly-shell-write: a heredoc fed to bash that writes into a checkout is refused",
          "bash <<'EOF'\n: > %s/x\nEOF" % RO_CHECKOUT_CMD, cwd=RO_CHECKOUT, session=FAKE_SESSION)
ro_refuse("readonly-shell-write: a heredoc script whose own redirect target is in a checkout is refused",
          "cat > %s/plant.sh <<'EOF'\n: > \"$f\"\nEOF" % RO_CHECKOUT_CMD, cwd=RO_CHECKOUT, session=FAKE_SESSION)
ro_refuse("readonly-shell-write: a scratchpad script holding a checkout write, run by bash in the same call, is refused",
          "cat > %s/plant.sh <<'EOF'\n: > %s/x\nEOF\nbash %s/plant.sh"
          % (RO_SCRATCH_CMD, RO_CHECKOUT_CMD, RO_SCRATCH_CMD), cwd=RO_CHECKOUT, session=FAKE_SESSION)
# A shell that may run the written script, however the call names it: the body's write into the checkout counts.
_WRITE = "cat > {0} <<'EOF'\n: > %s/x\nEOF\n" % RO_CHECKOUT_CMD
_PLANT = RO_SCRATCH_CMD + "/x.sh"
for _name, _command in (
        ("bash by its name after a cd", _WRITE.format(_PLANT) + "cd %s && bash x.sh" % RO_SCRATCH_CMD),
        ("./ after a cd", _WRITE.format(_PLANT) + "cd %s && ./x.sh" % RO_SCRATCH_CMD),
        ("bash by its full path, written by its name after a cd",
         "cd %s\n" % RO_SCRATCH_CMD + _WRITE.format("x.sh") + "bash " + _PLANT),
        ("bash of a loop variable", _WRITE.format(_PLANT) + "for f in %s; do bash $f; done" % _PLANT),
        ("verdict as a command", _WRITE.format(_PLANT) + "verdict " + _PLANT),
        ("compile-queue run as a command", _WRITE.format(_PLANT) + "compile-queue run -- " + _PLANT),
        ("find -exec bash {}", _WRITE.format(_PLANT) + "find %s -name x.sh -exec bash {} \\;" % RO_SCRATCH_CMD),
        ("its quoted variable path as a command",
         "S=%s\n" % RO_SCRATCH_CMD + _WRITE.format('"$S/x.sh"') + '"$S/x.sh"')):
    ro_refuse("readonly-shell-write: a scratchpad script holding a checkout write, run by %s, is refused" % _name,
              _command, cwd=RO_CHECKOUT, session=FAKE_SESSION)
ro_allow("readonly-shell-write: a script that writes only in the scratchpad, run by bash after a cd, is allowed",
         "cat > %s <<'EOF'\n: > %s/out\nEOF\ncd %s && bash x.sh" % (_PLANT, RO_SCRATCH_CMD, RO_SCRATCH_CMD),
         cwd=RO_CHECKOUT, session=FAKE_SESSION)


ro_refuse("readonly-shell-write: a redirect of a python heredoc's piped output into the checkout is refused",
          "python3 - <<'EOF' | wc -c >count.txt\nprint(1)\nEOF", cwd=RO_CHECKOUT, session=FAKE_SESSION)


# ---- F5. A relative write inside a red-run copy. The copy is a throwaway.
def ro_redrun(name, body, expected="deny"):
    """One case: a reviewer in a checkout runs `body` with bash -c in a red-run copy."""
    command = "~/.claude/bin/red-run 3241cf74f809 -- bash -c '%s'" % body
    (ro_allow if expected == "allow" else ro_refuse)("readonly-shell-write: " + name, command, cwd=RO_CHECKOUT,
                                                     session=FAKE_SESSION)


ro_redrun("a relative write inside a red-run copy is allowed",
          'cat > probe.py <<"EOF"\nprint(1)\nEOF\npython3 probe.py', "allow")
ro_redrun("an absolute write into a checkout from a red-run copy is refused", "echo x > %s/x" % RO_CHECKOUT_CMD)
ro_redrun("an absolute write into /tmp from a red-run copy is refused", "echo x > /tmp/probe.mjs")
ro_redrun("a write that .. takes out of a red-run copy is refused", "echo x > ../x")
ro_redrun("a write after a cd out of a red-run copy is refused", "cd %s && echo x > f" % RO_CHECKOUT_CMD)
ro_redrun("a write after a cd to an unknown folder in a red-run copy is refused", 'cd "$RO_UNSET" && echo x > f')
ro_redrun("a write under the home folder from a red-run copy is refused", "echo x > ~/probe.txt")
ro_redrun("a touch under env -C of a checkout from a red-run copy is refused", "env -C %s touch f" % RO_CHECKOUT_CMD)
ro_redrun("a write after an eval of a cd in a red-run copy is refused", 'eval "cd %s"; echo x > f' % RO_CHECKOUT_CMD)
ro_redrun("a write after a sourced script in a red-run copy is refused", ". %s/x.sh; echo x > f" % RO_SCRATCH_CMD)
ro_refuse("readonly-shell-write: a redirect of red-run's own output into the checkout is refused",
          "~/.claude/bin/red-run 3241cf74f809 -- bash -c 'ls' > out.txt", cwd=RO_CHECKOUT, session=FAKE_SESSION)
ro_refuse("readonly-shell-write: a relative write by bash -c with no red-run is refused",
          "bash -c 'echo x > probe.py'", cwd=RO_CHECKOUT, session=FAKE_SESSION)

# ---- F5. A git option that writes a file or runs a program. A reviewer's `git show --output=<file>` left an empty file in
# another session's checkout. git diff options write --output from each command below (tried on git 2.43).
RO_OUT = "ro-git-out.txt"
for _verb in ("show", "diff", "log -p", "diff-tree -p HEAD", "diff-index -p HEAD", "diff-files -p", "stash show",
              "whatchanged", "range-diff main...topic", "reflog", "shortlog HEAD", "rev-list HEAD", "blame f.txt",
              "annotate f.txt"):
    ro_refuse("readonly-shell-write: git %s --output=<file> writes a file, so it is refused" % _verb,
              "git %s --output=%s" % (_verb, RO_OUT))
for _name, _command in (
        ("--output and its file as two words", "git show --output %s HEAD" % RO_OUT),
        ("--output after blame -e, show email, which takes no word", "git blame -e --output=%s f.txt" % RO_OUT),
        ("--output after git -C and --no-pager", "git --no-pager -C . show --output=" + RO_OUT),
        ("--output of a git named by its path", "/usr/bin/git show --output=" + RO_OUT),
        ("--output inside bash -c", "bash -c 'git show --output=%s'" % RO_OUT),
        ("--output inside a command substitution", "x=$(git show --output=%s)" % RO_OUT),
        ("--output over ssh", "ssh host 'git show --output=/tmp/ro-git-out.txt'"),
        ("--output after a quoted hash", 'git log --grep="# x" --output=' + RO_OUT),
        ("--output after a lone apostrophe", 'git log --grep="don\'t" --output=' + RO_OUT),
        ("--output after a multi-line string", 'git log --grep="one\n# two" --output=' + RO_OUT),
        ("format-patch with no --stdout", "git format-patch -1"),
        ("format-patch -o a folder", "git format-patch -o out -1"),
        ("format-patch --output-directory", "git format-patch --output-directory=out -1"),
        ("format-patch --stdout with -o", "git format-patch --stdout -o out -1"),
        ("format-patch --stdout with --output, which git rejects after it makes the file",
         "git format-patch -1 --stdout --output=" + RO_OUT),
        ("archive -o", "git archive -o a.tar HEAD"),
        ("archive -o with the file joined", "git archive -oa.tar HEAD"),
        ("archive --output", "git archive --output=a.tar HEAD"),
        ("bundle create of a file", "git bundle create a.bundle HEAD"),
        ("bundle create -q of a file", "git bundle create -q a.bundle HEAD"),
        ("grep -O with no program, which opens the pager", "git grep -O needle"),
        ("grep -O with a program joined", "git grep -Oless needle"),
        ("grep -O in a flag cluster", "git grep -nOless needle"),
        ("grep --open-files-in-pager", "git grep --open-files-in-pager=less needle"),
        ("grep --op=, a short spelling git accepts", "git grep --op=less needle"),
        ("diff --ext-diff", "git diff --ext-diff"),
        ("show --ext-diff", "git show --ext-diff HEAD"),
        ("log -p --ext-diff", "git log -p --ext-diff"),
        ("-c diff.external= before diff", "git -c diff.external=prog diff"),
        ("-c DIFF.External= before diff, keys ignore case", "git -c DIFF.External=prog diff"),
        ("-c diff.external= before show --ext-diff", "git -c diff.external=prog show --ext-diff HEAD")):
    ro_refuse("readonly-shell-write: git %s is refused" % _name, _command)
ro_refuse("readonly-shell-write: a PowerShell git show --output is refused", "git show --output=" + RO_OUT,
          tool="PowerShell")
sh("readonly-shell-write: git -C a checkout show --output is refused from a scratchpad cwd, the file lands in the checkout",
   "git -C %s show --output=x.txt" % RO_CHECKOUT_CMD, "deny", RO_RULE, cwd=RO_SCRATCH, session=FAKE_SESSION,
   agent_id=RO_AGENT, agent_type="reviewer")
for _name, _command, _words in (
        ("--output", "git diff --output=" + RO_OUT, ("--output", "scratchpad")),
        ("format-patch", "git format-patch HEAD~1", ("format-patch", "--stdout")),
        ("grep -O", "git grep -O x", ("-O",)),
        ("--ext-diff", "git diff --ext-diff HEAD", ("--ext-diff",))):
    sh("readonly-shell-write: the refusal of git %s names the option and the way out" % _name, _command, "deny",
       RO_RULE, cwd=NOGIT, agent_id=RO_AGENT, agent_type="reviewer", carries=_words)

# Look-alikes and reads that write nothing.
for _name, _command in (
        ("a path named --output after --", "git log -- '--output'"),
        ("a path named --output=x after --", "git diff -- --output=x"),
        ("a --grep pattern that holds --output=", "git log --grep='--output=x'"),
        ("--output as the separate value of --grep", "git log --grep '--output=x'"),
        ("--output as the string -S searches", "git log -S '--output'"),
        ("a --grep pattern that holds --ext-diff", "git log --grep=--ext-diff"),
        ("a read of a branch whose name holds output", "git show origin/lane/readonly-git-output:hooks/guard.py"),
        ("a log of a branch whose name holds output", "git log origin/lane/readonly-git-output"),
        ("--output-indicator-new, which changes a printed mark", "git diff --output-indicator-new=+"),
        ("--output to /dev/null", "git diff --output=/dev/null"),
        ("--output to /dev/stdout", "git show --output=/dev/stdout"),
        ("the option as echoed text", "echo 'git show --output=x'"),
        ("the option in a comment", "git log # --output=x"),
        ("the option on a line of a multi-line string", 'echo "one # two\ngit show --output=x"'),
        ("the option in a heredoc body", "cat <<'EOF'\ngit show --output=x\nEOF"),
        ("format-patch --stdout", "git format-patch --stdout -1"),
        ("format-patch -h", "git format-patch -h"),
        ("archive printed into a pipe", "git archive HEAD | tar -t"),
        ("archive --list", "git archive --list"),
        ("bundle create to stdout", "git bundle create - HEAD | wc -c"),
        ("bundle verify", "git bundle verify a.bundle"),
        ("grep -o, only the match", "git grep -o needle"),
        ("grep -e -O, a pattern", "git grep -e -O"),
        ("grep -O after --, a path", "git grep needle -- -O"),
        ("diff -O, an order file", "git diff -Oorder.txt"),
        ("diff --no-ext-diff", "git -c diff.external=prog diff --no-ext-diff")):
    ro_allow("readonly-shell-write: git look-alike, %s is allowed" % _name, _command)
for _name, _command in (
        ("--output into its scratchpad", "git show --output=%s/show.txt" % RO_SCRATCH_CMD),
        ("--output after cd into its scratchpad", "cd %s && git -C %s show --output=%s/s.txt"
         % (RO_SCRATCH_CMD, RO_CHECKOUT_CMD, RO_SCRATCH_CMD)),
        ("format-patch -o its scratchpad", "git format-patch -o %s -1" % RO_SCRATCH_CMD),
        ("archive -o its scratchpad", "git archive -o %s/a.tar HEAD" % RO_SCRATCH_CMD),
        ("bundle create in its scratchpad", "git bundle create %s/a.bundle HEAD" % RO_SCRATCH_CMD)):
    ro_allow("readonly-shell-write: git into the scratchpad, %s is allowed" % _name, _command, session=FAKE_SESSION)
ro_allow("readonly-shell-write: a builder's git show --output is not judged", "git show --output=" + RO_OUT,
         agent_type="builder")
ro_allow("readonly-shell-write: a git show --output with no agent is not judged", "git show --output=" + RO_OUT,
         agent_id=None, agent_type=None)

# ---- G. The owner override: a timed override reaches a read-only agent until it ends, a one-act override does not.
RO_ROLES_LABEL = "readonly-shell-write: agent_brief's READ_ONLY set loads and names its roles"
RO_TIMED_LABEL = "readonly-shell-write: a timed override lifts a read-only agent's write until it ends"
RO_ONCE_LABEL = "readonly-shell-write: a one-act override does not lift a read-only agent's write"


def ro_ov_call(config, session, seconds):
    """A read-only reviewer's redirect to a file, at OV_T0 + seconds."""
    return ov_call("Bash", {"command": RO_WRITE}, NOGIT, config, session, seconds, agent_id=RO_AGENT,
                   agent_type="reviewer")


def ro_timed_override_check():
    config, session = ov_config("ro-timed"), "ov-ro-timed"
    ok, why = ov_story([("agent, no override", lambda: ro_ov_call(config, session, 0), "deny", RO_RULE)])
    if not ok:
        return False, why
    note = ov_type(config, session, "override 15m")
    ok, why = ov_story([
        ("agent, first call", lambda: ro_ov_call(config, session, 60), "allow", RO_RULE),
        ("agent, second call", lambda: ro_ov_call(config, session, 120), "allow", RO_RULE),
        ("agent at the end instant", lambda: ro_ov_call(config, session, OV_TIMED_SECONDS), "deny", RO_RULE),
    ], note)
    if not ok:
        return False, why
    return True, "a read-only agent is allowed under a timed override until it ends"


def ro_once_override_check():
    config, session = ov_config("ro-once"), "ov-ro-once"
    ok, why = ov_story([("agent, no override", lambda: ro_ov_call(config, session, 0), "deny", RO_RULE)])
    if not ok:
        return False, why
    note = ov_type(config, session, "override")
    ok, why = ov_story([
        ("agent under a one-act override", lambda: ro_ov_call(config, session, 60), "deny", RO_RULE),
        ("agent, the one-act override is still unspent", lambda: ro_ov_call(config, session, 120), "deny", RO_RULE),
    ], note)
    if not ok:
        return False, why
    return True, "a read-only agent stays refused under a one-act override"


# LOG_CHECKS_EXTRA joined LOG_CHECKS in section 40805, so these checks join LOG_CHECKS here, as section 42840 does.
for _label, _check in ((RO_ROLES_LABEL, ro_roles_check),
                       (RO_TIMED_LABEL, ro_timed_override_check),
                       (RO_ONCE_LABEL, ro_once_override_check)):
    LOG_FAMILY[_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((_label, _check),)
FIXTURELESS_CHECKS.add(ro_roles_check)

TEMP_DIR = None   # back to the system temp, as the sections before this one leave it
