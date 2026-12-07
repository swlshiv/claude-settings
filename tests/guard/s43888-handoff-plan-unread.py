# section 43888
# The handoff-plan-unread family (decision precompact-handoff, item 19). After a compaction, a main-session Agent or Task
# spawn whose brief names a plan the handoff points at is refused while the session has not read the plan's text on the
# record branch. Each fixture: the config dir holds the handoff and the plans flag; the checkout's origin/roadmap holds the
# plan the handoff names first, and not the second.
FAMILY = "handoff-plan-unread"
PU_RULE = "handoff-plan-unread"
PU_SID = "7d2a4c1e-0000-4000-8000-0000000b1a7e"   # the main session in these cases
PU_AGENT = "b8e4d0f2c3a14e69"                     # an agent's id on the payload
PU_SLUG = "restart-reread"                        # on the record branch
PU_GONE = "gone-plan"                             # pointed at by the handoff, not on the record branch
PU_PLAN = "plans/%s.md" % PU_SLUG
PU_TEXT = "# Restart reread plan\n\nSteps the plan holds.\n"
PU_CFG = os.path.join(ROOT, "pu-cfg")             # CLAUDE_CONFIG_DIR: the handoff and the plans flag
PU_REPO = os.path.join(ROOT, "pu-repo")           # a checkout whose clone holds origin/roadmap
PU_HANDOFF_TEXT = ("# Handoff\n\n## Work in flight\n"
                   "- `plan:%s` Restart the reread slice after a compaction.\n"
                   "- `plan:%s` A plan that is not on the record branch.\n" % (PU_SLUG, PU_GONE))
PU_PRIOR = "Prior work: fixture default, no real build."
PU_SPAWN = {"description": "restart", "prompt": PU_PRIOR + " Restart the reread slice. Read %s first." % PU_PLAN}
PU_GONE_SPAWN = {"description": "gone", "prompt": PU_PRIOR + " Look at plans/%s.md first." % PU_GONE}
PU_PLAIN = {"description": "look", "prompt": PU_PRIOR + " Read the repo and list its tests."}


def pu_paths():
    """(handoff, plans flag) under PU_CFG, from precompact_handoff, the one home of both paths."""
    with hu_config(PU_CFG):
        return ph.handoff_path(PU_SID), ph.plans_flag_path(PU_SID)


def _build_pu():
    """The handoff points at two plans and the plans flag is set. The checkout's origin/roadmap holds the first plan only."""
    handoff, flag = pu_paths()
    write(handoff, PU_HANDOFF_TEXT)
    write(flag, "1")
    make_repo(PU_REPO, {PU_PLAN: PU_TEXT})
    run_vcs(PU_REPO, "update-ref", "refs/remotes/origin/roadmap", "HEAD")


lazy_fixture([PU_CFG, PU_REPO], _build_pu)

# The unread plan's spawn is refused by this rule, and the reason names the remedy command. Agent and Task both count.
for _tool in ("Agent", "Task"):
    add("handoff-plan-unread: after compaction, a %s spawn that names an unread pointed plan is refused" % _tool,
        "deny", PU_RULE, tool=_tool, cwd=PU_REPO, session=PU_SID, config=PU_CFG,
        carries=("git show origin/roadmap:%s" % PU_PLAN,), **PU_SPAWN)
# Controls: an agent's own spawn passes, a spawn that names no plan passes, and a pointed plan the record branch does not
# give owes no read.
add("handoff-plan-unread: a spawn whose payload carries agent_id is allowed while the plan is unread",
    "allow", tool="Agent", cwd=PU_REPO, session=PU_SID, config=PU_CFG, agent_id=PU_AGENT, silent=True, **PU_SPAWN)
add("handoff-plan-unread: a spawn that names no pointed plan is allowed while a plan is unread",
    "allow", tool="Agent", cwd=PU_REPO, session=PU_SID, config=PU_CFG, silent=True, **PU_PLAIN)
add("handoff-plan-unread: a pointed plan the record branch does not give owes no read",
    "allow", tool="Agent", cwd=PU_REPO, session=PU_SID, config=PU_CFG, silent=True, **PU_GONE_SPAWN)
