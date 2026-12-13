# section 43881
FAMILY = "agent-tree-scratch"
#
# `agent-tree-scratch`. An agent's write of a scratch file inside a git checkout is refused. The scratch names are the
# ones six agent worktrees under claude-settings/.claude/worktrees held from Nov 23 to 26: `pr-body*.md` at any depth,
# anything under `.tmp/`, `tmp/*.sh` at the worktree root, and anything under `.claude/tmp/`. Those files kept the trees
# dirty and held a sweep. The refusal names the session scratchpad, where such files belong.
#
# Judged: a Write, an Edit, or a shell write (a redirect, an append, a heredoc) from a call with an `agent_id`, when the
# target sits inside a git checkout. Not judged: a call with no agent_id (the orchestrator), a target outside every checkout
# (the session scratchpad, a folder with no git), a read, a removal, a move out of the tree, and a file the worktree
# already tracks: an agent's edit of a tracked pr-body file passes, and a new untracked one is refused.
#
# Fixture: AGENTWT (section 00442), a real linked worktree under the primary's .claude/worktrees, the same shape as the
# incident. Every agent case runs there, so a refusal is judged inside a worktree and the passes are judged on their target.
# Red: each deny is an allow on the old code, an assert and not a crash. Each allow passes there too, as a control.

ATS_RULE = "agent-tree-scratch"
ATS_REMEDY = ("write the file in the session scratchpad",)   # the refusal's remedy names the session scratchpad
ATS_AGENT = "c4d1e8f2a0b93e75"            # an agent's id on the payload, in the shape AGENT_ID accepts
ATS_SAVED_TEMP = TEMP_DIR                 # put back at the end of this section
TEMP_DIR = os.path.join(ROOT, "tmp")      # the temp folder these cases read; the session scratchpad sits under it
ATS_TREE = AGENTWT                        # the agent's own linked worktree, built by section 00442
ATS_SCRATCH = os.path.join(TEMP_DIR, FAKE_SESSION, "scratchpad")   # this session's scratchpad: outside every worktree
ATS_SCRATCH_CMD = slash(ATS_SCRATCH)      # the same folder as a shell command names it (forward slashes)
ATS_TREE_CMD = slash(ATS_TREE)


def ats_write(name, expected, path, rule=None, tool="Write", cwd=ATS_TREE, agent_id=ATS_AGENT, **fields):
    """One Write or Edit case by an agent of this session, in the agent's worktree unless `cwd` says otherwise."""
    add(name, expected, rule, tool=tool, cwd=cwd, session=FAKE_SESSION, agent_id=agent_id,
        carries=ATS_REMEDY if expected == "deny" else (), file_path=path, **fields)


def ats_shell(name, expected, command, rule=None, cwd=ATS_TREE, agent_id=ATS_AGENT):
    """One shell case by an agent of this session, run in its worktree unless `cwd` says otherwise."""
    sh(name, command, expected, rule, cwd=cwd, session=FAKE_SESSION, agent_id=agent_id,
       carries=ATS_REMEDY if expected == "deny" else ())


# ---- A. Refused: an agent writes a scratch name inside its worktree, by Write or Edit.
ats_write("agent-tree-scratch: an agent's Write of pr-body.md at the worktree root is refused", "deny",
          os.path.join(ATS_TREE, "pr-body.md"), ATS_RULE, content="body\n")
ats_write("agent-tree-scratch: an agent's Write of a pr-body file at a nested depth is refused", "deny",
          os.path.join(ATS_TREE, "docs", "notes", "pr-body-3938.md"), ATS_RULE, content="body\n")
ats_write("agent-tree-scratch: an agent's Write of a pr-body file under .tmp/ is refused", "deny",
          os.path.join(ATS_TREE, ".tmp", "pr-body-new.md"), ATS_RULE, content="body\n")
ats_write("agent-tree-scratch: an agent's Write of any file under .tmp/ is refused", "deny",
          os.path.join(ATS_TREE, ".tmp", "scratch-note.txt"), ATS_RULE, content="note\n")
ats_write("agent-tree-scratch: an agent's Write of a shell script under tmp/ at the root is refused", "deny",
          os.path.join(ATS_TREE, "tmp", "cut1.sh"), ATS_RULE, content="echo 1\n")
ats_write("agent-tree-scratch: an agent's Write under .claude/tmp/ is refused", "deny",
          os.path.join(ATS_TREE, ".claude", "tmp", "pr-3938-body.md"), ATS_RULE, content="body\n")
ats_write("agent-tree-scratch: an agent's Edit of pr-body.md in its worktree is refused", "deny",
          os.path.join(ATS_TREE, "pr-body.md"), ATS_RULE, tool="Edit", old_string="a", new_string="b")

# ---- B. Refused: an agent writes a scratch name inside its worktree, by a shell redirect, append or heredoc.
ats_shell("agent-tree-scratch: an agent's > redirect to pr-body.md in its worktree is refused", "deny",
          "echo body > pr-body.md", ATS_RULE)
ats_shell("agent-tree-scratch: an agent's cat > redirect to .tmp/x in its worktree is refused", "deny",
          "cat > .tmp/x", ATS_RULE)
ats_shell("agent-tree-scratch: an agent's heredoc into tmp/cut1.sh in its worktree is refused", "deny",
          "cat > tmp/cut1.sh <<'EOF'\necho 1\nEOF", ATS_RULE)
ats_shell("agent-tree-scratch: an agent's >> append to pr-body.md in its worktree is refused", "deny",
          "echo body >> pr-body.md", ATS_RULE)
ats_shell("agent-tree-scratch: an agent's > redirect to pr-body.md by an absolute path in its worktree is refused",
          "deny", "echo body > " + ATS_TREE_CMD + "/pr-body.md", ATS_RULE)

# ---- C. Passes: the same scratch names in the session scratchpad, which sits outside every worktree.
ats_write("agent-tree-scratch: an agent's Write of pr-body.md in the session scratchpad passes", "allow",
          os.path.join(ATS_SCRATCH, "pr-body.md"), content="body\n")
ats_shell("agent-tree-scratch: an agent's > redirect to pr-body.md in the session scratchpad passes", "allow",
          "echo body > " + ATS_SCRATCH_CMD + "/pr-body.md")
ats_shell("agent-tree-scratch: an agent's cat > redirect to .tmp/x in the session scratchpad passes", "allow",
          "cat > " + ATS_SCRATCH_CMD + "/.tmp/x")

# ---- D. Passes: a call with no agent_id (the orchestrator), a write outside every worktree, and the names that are not scratch.
ats_write("agent-tree-scratch: a top-level session's Write of pr-body.md in a worktree passes", "allow",
          os.path.join(ATS_TREE, "pr-body.md"), agent_id=None, content="body\n")
ats_shell("agent-tree-scratch: a top-level session's cat > redirect to .tmp/x in a worktree passes", "allow",
          "cat > .tmp/x", agent_id=None)
ats_shell("agent-tree-scratch: a top-level session's > redirect to tmp/cut1.sh in a worktree passes", "allow",
          "echo 1 > tmp/cut1.sh", agent_id=None)
ats_write("agent-tree-scratch: an agent's Write of pr-body.md in a folder with no git passes", "allow",
          os.path.join(NOGIT, "pr-body.md"), cwd=NOGIT, content="body\n")
ats_write("agent-tree-scratch: an agent's Write of a tracked file named with tmp passes", "allow",
          os.path.join(ATS_TREE, "lint", "tmp_sweep.py"), content="print(1)\n")
ats_write("agent-tree-scratch: an agent's Write of tools/tmp.sh, a file named tmp not in a tmp folder, passes", "allow",
          os.path.join(ATS_TREE, "tools", "tmp.sh"), content="echo 1\n")
ats_shell("agent-tree-scratch: an agent's > redirect to tools/tmp.sh in its worktree passes", "allow",
          "echo 1 > tools/tmp.sh")
ats_write("agent-tree-scratch: an agent's Write of a pr-body file that is not .md passes", "allow",
          os.path.join(ATS_TREE, "docs", "pr-body.txt"), content="body\n")
ats_shell("agent-tree-scratch: an agent's cat of pr-body.md, a read, passes", "allow", "cat pr-body.md")

# ---- E. Passes: a cleanup, a move, and the .sh and tmp/ names the rule does not reach. Each has a mutant that refuses it.
ats_shell("agent-tree-scratch: an agent's rm of pr-body.md in its worktree passes", "allow", "rm pr-body.md")
ats_shell("agent-tree-scratch: an agent's mv of pr-body.md into the session scratchpad passes", "allow",
          "mv pr-body.md " + ATS_SCRATCH_CMD + "/")
ats_shell("agent-tree-scratch: an agent's mv of pr-body.md to a name outside the list in its worktree passes", "allow",
          "mv pr-body.md docs/body.md")
ats_write("agent-tree-scratch: an agent's Write of scripts/tmp-cut.sh, a .sh file outside tmp/, passes", "allow",
          os.path.join(ATS_TREE, "scripts", "tmp-cut.sh"), content="echo 1\n")
ats_write("agent-tree-scratch: an agent's Write of tmp/x.txt, a file under tmp/ that is not a .sh, passes", "allow",
          os.path.join(ATS_TREE, "tmp", "x.txt"), content="note\n")

# ---- F. A scratch-named file the worktree tracks: an edit of it passes, and a new untracked one is still refused.
# The tracked file is committed by section 00442 (TRACKED_SCRATCH_REL), and that fixture checks AGENTWT tracks it.
ats_write("agent-tree-scratch: an agent's Edit of a tracked pr-body file in its worktree passes", "allow",
          os.path.join(ATS_TREE, TRACKED_SCRATCH_REL), tool="Edit", old_string="tracked", new_string="edited")
ats_write("agent-tree-scratch: an agent's Write of a new untracked pr-body file in its worktree is refused", "deny",
          os.path.join(ATS_TREE, "docs", "notes", "pr-body-x.md"), ATS_RULE, content="body\n")

# ---- G. A failed tracked-file read refuses. Each guard copy here replaces the tracked read (`_git` in
# guard_agent_tree_scratch) with a stub: one returns None, one raises. The input is section F's tracked pr-body file,
# which the real read passes, so each deny comes from the failed read alone. A stub that did not apply would pass that
# file and fail its case. The None case is green on the old code (a None read refuses there). The raise case is red on
# the old code: a raise falls through to the catch-all, which passes the call.
ATS_NONE_DIR = os.path.join(ROOT, "ats-read-none")
ATS_NONE_GUARD = os.path.join(ATS_NONE_DIR, "hooks", "guard.py")
ATS_RAISE_DIR = os.path.join(ROOT, "ats-read-raise")
ATS_RAISE_GUARD = os.path.join(ATS_RAISE_DIR, "hooks", "guard.py")


def ats_read_copy(folder, stub):
    """A guard copy under `folder`, its tracked read replaced by `stub`: one module-level `_git` appended to the copied
    guard_agent_tree_scratch.py, which the tracked check calls by that name."""
    hooks = os.path.join(folder, "hooks")
    os.makedirs(hooks, exist_ok=True)
    copy_guard_family(hooks)
    with open(os.path.join(hooks, "guard_agent_tree_scratch.py"), "a", encoding="utf-8") as handle:
        handle.write("\n# Test stub: the tracked-file read, replaced for this copy only.\n" + stub)


def build_ats_read_none():
    ats_read_copy(ATS_NONE_DIR, "def _git(*args, **kwargs):\n    return None\n")


def build_ats_read_raise():
    ats_read_copy(ATS_RAISE_DIR, 'def _git(*args, **kwargs):\n    raise OSError("the tracked read failed")\n')


lazy_fixture([ATS_NONE_GUARD], build_ats_read_none)
lazy_fixture([ATS_RAISE_GUARD], build_ats_read_raise)

ats_write("agent-tree-scratch: a None tracked read refuses an agent's Edit of a tracked pr-body file", "deny",
          os.path.join(ATS_TREE, TRACKED_SCRATCH_REL), ATS_RULE, tool="Edit", old_string="tracked",
          new_string="edited", guard=ATS_NONE_GUARD)
ats_write("agent-tree-scratch: a raising tracked read refuses an agent's Edit of a tracked pr-body file", "deny",
          os.path.join(ATS_TREE, TRACKED_SCRATCH_REL), ATS_RULE, tool="Edit", old_string="tracked",
          new_string="edited", guard=ATS_RAISE_GUARD)

# ---- H. The match is case-blind. A name in any case is the same scratch name: the verdict reads the name's text, so a
# case-insensitive Mac disk and a case-sensitive Linux CI read these the same. Each deny passes on the old code.
ats_write("agent-tree-scratch: an agent's Write of PR-BODY.md at the worktree root is refused", "deny",
          os.path.join(ATS_TREE, "PR-BODY.md"), ATS_RULE, content="body\n")
ats_write("agent-tree-scratch: an agent's Write of a file under .TMP/ in its worktree is refused", "deny",
          os.path.join(ATS_TREE, ".TMP", "x"), ATS_RULE, content="note\n")
ats_shell("agent-tree-scratch: an agent's > redirect to PR-BODY.md in its worktree is refused", "deny",
          "echo body > PR-BODY.md", ATS_RULE)
ats_shell("agent-tree-scratch: an agent's cat > redirect to .TMP/x in its worktree is refused", "deny",
          "cat > .TMP/x", ATS_RULE)

TEMP_DIR = ATS_SAVED_TEMP
